#!/usr/bin/env python3
"""Conexiones apernadas concéntricas en tracción (AISC 360-22, LRFD) y gramiles de ángulos.

Unidades: mm, kN, MPa. Solo biblioteca estándar.

  python conexion.py calcular datos.json
  python conexion.py gramil --sistema AISC --ala 102 [--lineas 2] [--perno M20]
  python conexion.py gramil --sistema ICHA --ala 100 --tabla gramiles_icha.json

Código de salida: 0 cumple, 1 no cumple, 2 datos inválidos o tabla faltante.

Ejes: x en la dirección de la fuerza, desde el extremo libre del miembro;
y transversal, desde el talón del ángulo o desde un borde de la plancha.
La cartela termina en x = máx(x) + borde_fuerza.
"""
import argparse
import json
import math
import sys

PULG = 25.4

# d: (d, dh estándar, borde mínimo, Tb A325, Tb A490). Tablas J3.3/J3.3M, J3.4/J3.4M, J3.1/J3.1M.
PERNOS = {
    "M12": (12, 14, 18, 49, 72),
    "M16": (16, 18, 22, 91, 114),
    "M20": (20, 22, 26, 142, 179),
    "M22": (22, 24, 28, 176, 221),
    "M24": (24, 27, 30, 205, 257),
    "M27": (27, 30, 34, 267, 334),
    "M30": (30, 33, 38, 326, 408),
    "M36": (36, 39, 46, 475, 595),
}
_KIP = 4.44822
for _n, _d, _dh, _le, _a, _b in (
    ("1/2", 1 / 2, 9 / 16, 3 / 4, 12, 15), ("5/8", 5 / 8, 11 / 16, 7 / 8, 19, 24),
    ("3/4", 3 / 4, 13 / 16, 1, 28, 35), ("7/8", 7 / 8, 15 / 16, 9 / 8, 39, 49),
    ("1", 1, 9 / 8, 5 / 4, 51, 64), ("1-1/8", 9 / 8, 5 / 4, 3 / 2, 64, 80),
    ("1-1/4", 5 / 4, 11 / 8, 13 / 8, 81, 102),
):
    PERNOS[_n] = (_d * PULG, _dh * PULG, _le * PULG, _a * _KIP, _b * _KIP)

# Fnv (MPa), tabla J3.2. N: hilo en el plano de corte; X: hilo excluido.
FNV = {"A307": 190, "A325N": 370, "A325X": 470, "A490N": 470, "A490X": 580}

# Tabla AISC 1-7A (15.ª ed., por fuentes secundarias), en pulgadas: ala -> (g, g1, g2)
GRAMIL_AISC = {
    8: (4.5, 3, 3), 7: (4, 2.5, 3), 6: (3.5, 2.25, 2.5), 5: (3, 2, 2), 4: (2.5,), 3.5: (2,),
    3: (1.75,), 2.5: (1.375,), 2: (1.125,), 1.75: (1,), 1.5: (0.875,), 1.375: (0.875,),
    1.25: (0.75,), 1: (0.625,),
}


class ErrorDatos(Exception):
    pass


def campos(d, donde, req, opc=()):
    if not isinstance(d, dict):
        raise ErrorDatos(f"{donde}: se esperaba un objeto")
    falta = [k for k in req if k not in d]
    sobra = [k for k in d if k not in req and k not in opc]
    if falta or sobra:
        raise ErrorDatos(f"{donde}: faltan {falta or '—'}; no reconocidos {sobra or '—'}")


def positivos(d, donde, claves):
    for k in claves:
        if k in d and (isinstance(d[k], bool) or not isinstance(d[k], (int, float)) or not d[k] > 0):
            raise ErrorDatos(f"{donde}.{k}: debe ser un número mayor que 0")


def fnv(grado):
    """Grado de FNV, o clase ISO con sufijo N/X (p. ej. '8.8N'): 0,450 Fu / 0,563 Fu."""
    if grado in FNV:
        return FNV[grado]
    if grado[:-1] in ("4.6", "5.6", "8.8", "10.9") and grado[-1] in "NX":
        fu = int(grado[:-1].split(".")[0]) * 100
        return (0.450 if grado[-1] == "N" else 0.563) * fu
    raise ErrorDatos(f"perno.grado '{grado}': usar {', '.join(FNV)} o clase ISO con N/X (8.8N, 10.9X)")


# --- Geometría -------------------------------------------------------------

def ancho_neto(pernos, w, dn):
    """Menor ancho neto entre todas las cadenas de borde a borde (B4.3b): w - Σdn + Σs²/4g."""
    mejor = {}
    for x, y in sorted(pernos, key=lambda p: p[1]):
        previas = [c + (x - x0) ** 2 / (4 * (y - y0)) for (x0, y0), c in mejor.items() if y0 < y]
        mejor[(x, y)] = min([0.0] + previas) - dn
    return w + min(mejor.values())


def lineas(pernos):
    d = {}
    for x, y in pernos:
        d.setdefault(y, []).append(x)
    return [(y, sorted(xs)) for y, xs in sorted(d.items())]


def distancias_libres(pernos, dh):
    """lc de cada perno al desgarrar hacia x = 0 (borde libre u orificio anterior de su franja)."""
    out = {}
    for x, y in pernos:
        antes = [xa for xa, ya in pernos if xa < x and abs(ya - y) < dh]
        out[(x, y)] = x - max(antes) - dh if antes else x - dh / 2
    return out


def bloques(pernos, y_izq, y_der, dn):
    """Bloques de corte hacia x = 0: (nombre, Lgv, Lnv, Lnt, fracción de pernos).

    y_izq / y_der: bordes laterales libres; None si por ese lado no hay borde (talón de un ángulo).
    """
    ls = lineas(pernos)
    n = len(pernos)

    def corte(i):
        xs = ls[i][1]
        return xs[-1], xs[-1] - (len(xs) - 0.5) * dn

    def tension(i, j):
        """Ancho neto entre los pernos extremos de las líneas i y j."""
        costo = {i: 0.0}
        for k in range(i + 1, j + 1):
            costo[k] = min(
                costo[m] + (ls[k][0] - ls[m][0])
                + (ls[k][1][-1] - ls[m][1][-1]) ** 2 / (4 * (ls[k][0] - ls[m][0])) - dn
                for m in range(i, k))
        return costo[j]

    def frac(i, j):
        return sum(len(xs) for _, xs in ls[i:j + 1]) / n

    u = len(ls) - 1
    res = []
    for i in range(len(ls)):
        gv, nv = corte(i)
        if y_der is not None:
            res.append((f"L línea {i + 1} → borde y mayor", gv, nv,
                        tension(i, u) + y_der - ls[u][0] - dn / 2, frac(i, u)))
        if y_izq is not None:
            res.append((f"L línea {i + 1} → borde y menor", gv, nv,
                        tension(0, i) + ls[0][0] - y_izq - dn / 2, frac(0, i)))
        for j in range(i + 1, len(ls)):
            gj, nj = corte(j)
            res.append((f"U líneas {i + 1}-{j + 1}", gv + gj, nv + nj, tension(i, j), frac(i, j)))
            if y_izq is not None and y_der is not None:
                res.append((f"exteriores a líneas {i + 1} y {j + 1}", gv + gj, nv + nj,
                            tension(0, i) + ls[0][0] - y_izq + tension(j, u) + y_der - ls[u][0] - dn,
                            frac(0, i) + frac(j, u)))
    return res


# --- Cálculo ---------------------------------------------------------------

def leer(datos):
    campos(datos, "raíz", ("Pu", "perno", "miembro", "lineas", "cartela"),
           ("nombre", "dc_max", "minimos_d", "deslizamiento", "intemperie"))
    positivos(datos, "raíz", ("Pu", "dc_max"))
    p, m, c = datos["perno"], datos["miembro"], datos["cartela"]
    campos(p, "perno", ("d", "grado"), ("planos", "golilla"))
    positivos(p, "perno", ("golilla",))
    if str(p["d"]) not in PERNOS:
        raise ErrorDatos(f"perno.d '{p['d']}': usar uno de {', '.join(PERNOS)}")
    tipo = m.get("tipo") if isinstance(m, dict) else None
    if tipo == "angulo":
        req = ("tipo", "cantidad", "ala_conectada", "ala_libre", "t", "Fy", "Fu")
        campos(m, "miembro", req, ("Ag", "x_barra", "k"))
        if m["cantidad"] not in (1, 2):
            raise ErrorDatos("miembro.cantidad: 1 o 2 ángulos")
    elif tipo == "plancha":
        req = ("tipo", "ancho", "t", "Fy", "Fu")
        campos(m, "miembro", req)
    else:
        raise ErrorDatos("miembro.tipo: 'angulo' o 'plancha'")
    positivos(m, "miembro", [k for k in req if k != "tipo"] + ["Ag", "x_barra", "k"])
    campos(c, "cartela", ("t", "Fy", "Fu", "borde_fuerza", "borde_lateral"))
    positivos(c, "cartela", ("t", "Fy", "Fu", "borde_fuerza"))
    bl = c["borde_lateral"]
    if not (isinstance(bl, list) and len(bl) == 2):
        raise ErrorDatos("cartela.borde_lateral: [desde la línea de menor y, desde la de mayor y]")
    positivos(dict(enumerate(bl)), "cartela.borde_lateral", (0, 1))
    pernos = []
    if not isinstance(datos["lineas"], list) or not datos["lineas"]:
        raise ErrorDatos("lineas: lista de {y, x: [...]}")
    for i, l in enumerate(datos["lineas"]):
        campos(l, f"lineas[{i}]", ("y", "x"))
        if not isinstance(l["x"], list) or not l["x"]:
            raise ErrorDatos(f"lineas[{i}].x: lista de posiciones")
        positivos(l, f"lineas[{i}]", ("y",))
        positivos(dict(enumerate(l["x"])), f"lineas[{i}].x", range(len(l["x"])))
        pernos += [(float(x), float(l["y"])) for x in l["x"]]
    if len(set(pernos)) != len(pernos):
        raise ErrorDatos("lineas: hay pernos repetidos")
    if len(pernos) < 2:
        raise ErrorDatos("lineas: se necesitan al menos 2 pernos")
    ancho = m["ala_conectada"] if tipo == "angulo" else m["ancho"]
    dh = PERNOS[str(p["d"])][1]
    y_min = m["t"] if tipo == "angulo" else 0
    for x, y in pernos:
        if x <= dh / 2 or y - dh / 2 <= y_min or y + dh / 2 >= ancho:
            raise ErrorDatos(f"perno en ({x:g}, {y:g}): el agujero de {dh:g} mm no cabe en el miembro")
    for i, a in enumerate(pernos):
        for b in pernos[i + 1:]:
            if math.dist(a, b) <= dh:
                raise ErrorDatos(f"los agujeros en {a} y {b} se traslapan")
    if min(bl + [c["borde_fuerza"]]) <= dh / 2:
        raise ErrorDatos("cartela: una distancia al borde no deja caber el agujero")
    return pernos


def calcular(datos):
    """Devuelve (filas, detalles, avisos, detalles_ok). Fila: (estado límite, cláusula, φRn kN, D/C)."""
    pernos = leer(datos)
    p, m, c = datos["perno"], datos["miembro"], datos["cartela"]
    Pu = datos["Pu"]
    d, dh, le_min, tb325, tb490 = PERNOS[str(p["d"])]
    dn = dh + (2 if str(p["d"]).startswith("M") else PULG / 16)
    n = len(pernos)
    xs, ys = [q[0] for q in pernos], [q[1] for q in pernos]
    xmax, largo = max(xs), max(xs) - min(xs)
    angulo = m["tipo"] == "angulo"
    nm = m["cantidad"] if angulo else 1
    ancho = m["ala_conectada"] if angulo else m["ancho"]
    planos = p.get("planos", nm)
    if planos not in (1, 2) or (angulo and planos != nm):
        raise ErrorDatos("perno.planos: 1 o 2; en ángulos debe ser igual a la cantidad (2 = uno a cada lado)")
    tm = m["t"] * nm
    filas, avisos, geo = [], [], []

    def fila(nombre, cl, R, frac=1.0):
        R /= 1000
        filas.append((nombre, cl, R, Pu * frac / R if R > 0 else math.inf))

    # Geometría
    def chequeo(nombre, valor, limite, cl, minimo=True, aviso=False):
        ok = valor >= limite - 1e-6 if minimo else valor <= limite + 1e-6
        geo.append((nombre, valor, ("≥ " if minimo else "≤ ") + f"{limite:.1f}", cl,
                    "OK" if ok else ("AVISO" if aviso else "NO CUMPLE")))
        return ok

    s_min = min(math.dist(a, b) for i, a in enumerate(pernos) for b in pernos[i + 1:])
    chequeo("Espaciamiento mínimo", s_min, max(8 / 3 * d, dh + d), "J3.4")
    chequeo("Espaciamiento recomendado 3d", s_min, 3 * d, "J3.4", aviso=True)
    bl = c["borde_lateral"]
    bordes = [("Miembro, borde en la fuerza", min(xs), m["t"], "f"),
              ("Miembro, borde lateral" + (" (punta del ala)" if angulo else ""), ancho - max(ys), m["t"], "l")]
    if not angulo:
        bordes.append(("Miembro, borde lateral (y = 0)", min(ys), m["t"], "l"))
    bordes += [("Cartela, borde en la fuerza", c["borde_fuerza"], c["t"], "f"),
               ("Cartela, borde lateral", min(bl), c["t"], "l")]
    for nombre, v, t, _ in bordes:
        if chequeo(nombre + ", mín.", v, d, "J3.4, nota [a]"):
            if not chequeo(nombre + ", tabla", v, le_min, "tabla J3.4M", aviso=True):
                avisos.append(f"{nombre}: {v:.1f} mm es menor que la tabla J3.4M ({le_min:.1f}); solo se admite "
                              "si cumplen J3.11 y J4, y conviene corregirlo.")
    # Máximos: al borde más cercano (la cartela puede ser más ancha lejos de los pernos)
    for nombre, v, t, _ in bordes:
        chequeo(nombre + ", máx.", v, min(12 * t, 150), "J3.6", minimo=False,
                aviso=nombre == "Cartela, borde lateral")
    consecutivos = [b - a for _, l in lineas(pernos) for a, b in zip(l, l[1:])]
    if consecutivos:
        tf = min(m["t"], c["t"])
        lim = min(14 * tf, 180) if datos.get("intemperie") else min(24 * tf, 300)
        chequeo("Espaciamiento máximo en la línea", max(consecutivos), lim, "J3.6", minimo=False)
    if "minimos_d" in datos:
        md = datos["minimos_d"]
        campos(md, "minimos_d", ("paso", "borde_fuerza", "borde_lateral"))
        positivos(md, "minimos_d", md)
        chequeo("Espaciamiento, norma del proyecto", s_min, md["paso"] * d, "minimos_d")
        for nombre, v, _, k in bordes:
            chequeo(nombre + ", norma del proyecto", v,
                    md["borde_fuerza" if k == "f" else "borde_lateral"] * d, "minimos_d")
    if angulo:
        if "k" in m and "golilla" in p:
            chequeo("Golilla fuera del filete (y − k)", min(ys) - m["k"], p["golilla"] / 2, "geometría")
        else:
            avisos.append("Asiento de la golilla sobre el filete no verificado: indicar miembro.k y perno.golilla.")
    if n and any(len(l) < 2 for _, l in lineas(pernos)):
        avisos.append("Hay líneas con un solo perno: el miembro puede girar respecto de la cartela.")

    # Pernos y aplastamiento/desgarro
    f_largo = 0.833 if largo > 950 else 1.0
    r_corte = 0.75 * fnv(p["grado"]) * f_largo * math.pi * d ** 2 / 4 * planos
    fila(f"Corte de pernos ({planos} plano{'s' if planos > 1 else ''})", "J3.7, tabla J3.2", n * r_corte)
    Xg = xmax + c["borde_fuerza"]
    espejo = [(Xg - x, y) for x, y in pernos]
    lc_m, lc_c = distancias_libres(pernos, dh), distancias_libres(espejo, dh)
    ap_m = [0.75 * min(2.4 * d, 1.2 * lc_m[q]) * tm * m["Fu"] for q in pernos]
    ap_c = [0.75 * min(2.4 * d, 1.2 * lc_c[q]) * c["t"] * c["Fu"] for q in espejo]
    fila("Aplastamiento y desgarro, miembro", "J3.11a", sum(ap_m))
    fila("Aplastamiento y desgarro, cartela", "J3.11a", sum(ap_c))
    fila("Grupo de pernos (mínimo por perno)", "J3.7 + J3.11", sum(min(r_corte, a, b) for a, b in zip(ap_m, ap_c)))

    # Deslizamiento crítico
    if "deslizamiento" in datos:
        ds = datos["deslizamiento"]
        campos(ds, "deslizamiento", ("mu",), ("Tb",))
        positivos(ds, "deslizamiento", ("mu", "Tb"))
        tb = ds.get("Tb") or {"A325": tb325, "A490": tb490}.get(p["grado"][:4])
        if not tb:
            raise ErrorDatos("deslizamiento.Tb: indicar la pretensión mínima (kN) para este grado")
        fila("Deslizamiento crítico", "J3.9", n * ds["mu"] * 1.13 * tb * 1000 * planos)

    # Miembro
    if angulo:
        b, a, t = m["ala_conectada"], m["ala_libre"], m["t"]
        A1 = t * (a + b - t)
        Ag = m.get("Ag", A1)
        xb = m.get("x_barra", (b * t * t / 2 + (a - t) * t * (a + t) / 2) / A1)
        An = Ag + (ancho_neto(pernos, 0, dn)) * t
        candidatos = {"área conectada/área bruta": min(b * t / Ag, 1.0)}
        if largo > 0:
            candidatos["1 − x̄/l"] = 1 - xb / largo
        por_linea = min(len(l) for _, l in lineas(pernos))
        if por_linea >= 3:
            candidatos["caso 8"] = 0.80 if por_linea >= 4 else 0.60
        crit, U = max(candidatos.items(), key=lambda kv: kv[1])
        info = f"Ag = {Ag * nm:.0f} mm², An = {An * nm:.0f} mm², x̄ = {xb:.1f} mm, U = {U:.3f} ({crit})"
        izq = None
    else:
        Ag = ancho * m["t"]
        An, U, izq = ancho_neto(pernos, ancho, dn) * m["t"], 1.0, 0
        info = f"Ag = {Ag:.0f} mm², An = {An:.0f} mm², U = 1,0"
    fila("Fluencia del área bruta, miembro", "D2(a)", 0.90 * m["Fy"] * Ag * nm)
    fila("Rotura del área neta, miembro", "D2(b), D3", 0.75 * m["Fu"] * An * U * nm)

    def bloque(quien, qs, y0, y1, t, Fy, Fu):
        res = []
        for nombre, gv, nv, nt, fr in bloques(qs, y0, y1, dn):
            R = 0.75 * (min(0.6 * Fu * nv, 0.6 * Fy * gv) + Fu * nt) * t
            res.append((R / fr, nombre, R, fr))
        if not res:
            avisos.append(f"Bloque de corte, {quien}: no hay camino posible con esta geometría.")
            return
        _, nombre, R, fr = min(res)
        extra = "" if fr > 0.999 else f", {fr:.0%} de Pu"
        fila(f"Bloque de corte, {quien} ({nombre}{extra})", "J4.3", R, fr)

    bloque("miembro", pernos, izq, ancho, tm, m["Fy"], m["Fu"])

    # Cartela: Whitmore a 30° desde el primer perno hasta la última fila
    bloque("cartela", espejo, min(ys) - bl[0], max(ys) + bl[1], c["t"], c["Fy"], c["Fu"])
    abre = largo * math.tan(math.radians(30))
    lw = max(ys) - min(ys) + min(abre, bl[0]) + min(abre, bl[1])
    fila("Fluencia en Whitmore, cartela", "J4.1(a)", 0.90 * c["Fy"] * lw * c["t"])
    fila("Rotura en Whitmore, cartela", "J4.1(b)", 0.75 * c["Fu"] * max(ancho_neto(pernos, lw, dn), 0) * c["t"])
    info += f"; ancho de Whitmore = {lw:.0f} mm"
    if largo == 0:
        avisos.append("Una sola fila de pernos: el ancho de Whitmore no se abre y U queda sin longitud l.")
    return filas, geo, avisos, info


def informe(datos):
    filas, geo, avisos, info = calcular(datos)
    lim = datos.get("dc_max", 1.0)
    p = datos["perno"]
    print(f"# {datos.get('nombre', 'Conexión apernada')}\n")
    print(f"Pu = {datos['Pu']:g} kN (LRFD) · {sum(len(l['x']) for l in datos['lineas'])} pernos {p['d']} {p['grado']}"
          f" · D/C máx. {lim:g}\n\n{info}\n")
    print("| Estado límite | AISC 360-22 | φRn (kN) | D/C | |\n|---|---|---|---|---|")
    gob = max(filas, key=lambda f: f[3])
    for f in filas:
        est = "OK" if f[3] <= lim else "NO CUMPLE"
        print(f"| {f[0]} | {f[1]} | {f[2]:.0f} | {f[3]:.2f} | {est}{' ← gobierna' if f is gob else ''} |")
    print("\n| Detallamiento (mm) | Valor | Límite | Fuente | |\n|---|---|---|---|---|")
    for g in geo:
        print(f"| {g[0]} | {g[1]:.1f} | {g[2]} | {g[3]} | {g[4]} |")
    avisos += ["No incluye: pandeo de la cartela en compresión, soldadura de la cartela, efecto palanca, "
               "grupos excéntricos ni holgura de llave. En diagonales sísmicas, Pu debe ser la demanda por capacidad."]
    print("\nAvisos:\n" + "\n".join("- " + a for a in avisos))
    ok = gob[3] <= lim and all(g[4] != "NO CUMPLE" for g in geo)
    print(f"\n**{'CUMPLE' if ok else 'NO CUMPLE'}** — D/C = {gob[3]:.2f}: {gob[0]}")
    return 0 if ok else 1


# --- Gramiles --------------------------------------------------------------

def gramil(sistema, ala, n_lineas, tabla=None):
    """Posiciones y (mm, desde el talón), diámetro máximo o None, y fuente."""
    if sistema == "AISC":
        if tabla:
            raise ErrorDatos("--tabla solo se usa con --sistema ICHA")
        # 0,5 mm admite el redondeo al milímetro (102 = 4") y rechaza alas métricas como 50 o 45
        nom = next((k for k in GRAMIL_AISC if abs(k * PULG - ala) <= 0.5), None)
        if nom is None:
            raise ErrorDatos(f"ala de {ala:g} mm: no corresponde a un ángulo en pulgadas de la tabla 1-7A. "
                             "Si el perfil es nacional, usar --sistema ICHA con su tabla")
        v = [q * PULG for q in GRAMIL_AISC[nom]]
        g, dos, dmax = v[0], v[1:], None
        fuente = "AISC tabla 1-7A, 15.ª ed. (fuentes secundarias; confirmar en el manual)"
    else:
        if not tabla:
            raise ErrorDatos("falta la tabla ICHA 3-1-a (--tabla archivo.json). No se reemplaza por valores AISC: "
                             "pedir la tabla o el gramil estándar del proyecto")
        campos(tabla, "tabla", ("fuente", "gramiles"))
        e = tabla["gramiles"].get(f"{ala:g}")
        if e is None:
            raise ErrorDatos(f"la tabla ICHA entregada no tiene el ala de {ala:g} mm")
        campos(e, f"gramiles[{ala:g}]", ("g",), ("g1", "g2", "d_max"))
        positivos(e, f"gramiles[{ala:g}]", e)
        g, dos, dmax = e["g"], [e[k] for k in ("g1", "g2") if k in e], e.get("d_max")
        fuente = tabla["fuente"]
    if n_lineas == 1:
        return [g], dmax, fuente
    if len(dos) != 2:
        raise ErrorDatos(f"ala de {ala:g} mm: la tabla no admite dos líneas de pernos")
    return [dos[0], dos[0] + dos[1]], dmax, fuente


def cmd_gramil(a):
    tabla = None
    if a.tabla:
        with open(a.tabla, encoding="utf-8") as f:
            tabla = json.load(f)
    ys, dmax, fuente = gramil(a.sistema, a.ala, a.lineas, tabla)
    print(f"Ala {a.ala:g} mm, {a.lineas} línea(s). Fuente: {fuente}")
    for i, y in enumerate(ys, 1):
        print(f"  línea {i}: {y:.1f} mm desde el talón")
    borde = a.ala - ys[-1]
    print(f"  borde a la punta del ala: {borde:.1f} mm")
    if not a.perno:
        return 0
    if a.perno not in PERNOS:
        raise ErrorDatos(f"--perno: usar uno de {', '.join(PERNOS)}")
    d, _, le, *_ = PERNOS[a.perno]
    malo = []
    if borde < le:
        malo.append(f"borde {borde:.1f} < {le:.1f} mm (tabla J3.4M)")
    if dmax and d > dmax:
        malo.append(f"d = {d:g} > máximo de la tabla para el ala, {dmax:g} mm")
    if len(ys) == 2 and ys[1] - ys[0] < 8 / 3 * d:
        malo.append(f"líneas a {ys[1] - ys[0]:.1f} < {8 / 3 * d:.1f} mm (2⅔d); alternar los pernos o bajar d")
    print(f"  {a.perno}: " + ("; ".join(malo) if malo else "compatible con el ala"))
    return 1 if malo else 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Conexiones apernadas en tracción (AISC 360-22 LRFD)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("calcular", help="verifica la conexión descrita en un JSON")
    s.add_argument("archivo")
    s = sub.add_parser("gramil", help="gramil de un ala de ángulo")
    s.add_argument("--sistema", required=True, choices=("AISC", "ICHA"))
    s.add_argument("--ala", required=True, type=float, help="mm")
    s.add_argument("--lineas", type=int, choices=(1, 2), default=1)
    s.add_argument("--perno")
    s.add_argument("--tabla", help="JSON con la tabla ICHA")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "gramil":
            return cmd_gramil(a)
        with open(a.archivo, encoding="utf-8") as f:
            return informe(json.load(f))
    except (ErrorDatos, OSError, json.JSONDecodeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
