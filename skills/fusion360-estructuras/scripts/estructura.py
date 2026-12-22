#!/usr/bin/env python3
"""Estructura de acero desde un JSON: lista de materiales y script para Fusion 360.

  python estructura.py lista datos.json [--csv lista.csv]
  python estructura.py script datos.json -o modelo_fusion.py

Unidades: mm y kg. Solo biblioteca estándar. Formato de datos: references/datos.md
"""
import argparse
import csv
import hashlib
import json
import math
import os
import sys

RHO = 7850e-9  # kg/mm3
EPS = 1e-6


class ErrorDatos(Exception):
    pass


# --- Vectores ----------------------------------------------------------------
def suma(a, b, k=1.0):
    return [x + k * y for x, y in zip(a, b)]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cruz(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def unit(v, donde="vector"):
    n = math.sqrt(dot(v, v))
    if n < EPS:
        raise ErrorDatos(f"{donde}: largo nulo")
    return [x / n for x in v]


def ejes(p0, p1, giro, donde):
    """U, V, A. V es la dirección más cercana a la vertical; en elementos verticales U = X, V = Y."""
    a = unit(suma(p1, p0, -1), donde)
    if math.hypot(a[0], a[1]) < 1e-4:
        v = unit(cruz(a, [1, 0, 0]))
    else:
        v = unit(suma([0, 0, 1], a, -a[2]))
    u = cruz(v, a)
    c, s = math.cos(math.radians(giro)), math.sin(math.radians(giro))
    return ([c * x + s * y for x, y in zip(u, v)], [c * y - s * x for x, y in zip(u, v)], a)


# --- Datos -------------------------------------------------------------------
def campos(d, donde, req, opc=()):
    if not isinstance(d, dict):
        raise ErrorDatos(f"{donde}: se esperaba un objeto")
    falta = [k for k in req if k not in d]
    sobra = [k for k in d if k not in req and k not in opc]
    if falta or sobra:
        raise ErrorDatos(f"{donde}: faltan {falta or '—'}; no reconocidos {sobra or '—'}")


def num(v, donde, positivo=False):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or (positivo and v <= 0):
        raise ErrorDatos(f"{donde}: debe ser un número{' mayor que 0' if positivo else ''}")
    return float(v)


def vec(v, donde, n=3):
    if not isinstance(v, list) or len(v) != n:
        raise ErrorDatos(f"{donde}: se esperaban {n} números")
    return [num(x, donde) for x in v]


# --- Secciones ---------------------------------------------------------------
# Sección = lista de lazos; el primero es el exterior. Lazo = {"v": [[u, v, r], ...]} o {"c": [u, v, d]}.
PERFIL = {
    "W": (("d", "bf", "tf", "tw"), ("r",)),
    "C": (("d", "bf", "tf", "tw"), ("r",)),
    "L": (("a", "b", "t"), ("r",)),
    "HSS": (("b", "h", "t"), ("r_ext",)),
    "CHS": (("D", "t"), ()),
    "PL": (("b", "t"), ()),
}


def rect(b, h, r=0.0):
    return {"v": [[-b / 2, -h / 2, r], [b / 2, -h / 2, r], [b / 2, h / 2, r], [-b / 2, h / 2, r]]}


def seccion(p, donde):
    tipo = p.get("tipo") if isinstance(p, dict) else None
    if tipo not in PERFIL:
        raise ErrorDatos(f"{donde}.tipo: usar {', '.join(PERFIL)}")
    req, opc = PERFIL[tipo]
    campos(p, donde, ("tipo",) + req, opc + ("kgm",))
    q = {k: num(p[k], f"{donde}.{k}", True) for k in req}
    r = num(p.get("r", 0), f"{donde}.r")
    if r < 0:
        raise ErrorDatos(f"{donde}.r: no puede ser negativo")
    mal = ErrorDatos(f"{donde}: dimensiones incompatibles")
    if tipo in "WC":
        d, bf, tf, tw = (q[k] for k in req)
        if 2 * (tf + r) >= d or tw + (2 * r if tipo == "W" else r) >= bf:
            raise mal
        h, i = d / 2, d / 2 - tf
        if tipo == "C":
            return [{"v": [[0, -h, 0], [bf, -h, 0], [bf, -i, 0], [tw, -i, r], [tw, i, r], [bf, i, 0], [bf, h, 0], [0, h, 0]]}]
        b, w = bf / 2, tw / 2
        return [{"v": [[-b, -h, 0], [b, -h, 0], [b, -i, 0], [w, -i, r], [w, i, r], [b, i, 0],
                       [b, h, 0], [-b, h, 0], [-b, i, 0], [-w, i, r], [-w, -i, r], [-b, -i, 0]]}]
    if tipo == "L":
        a, b, t = (q[k] for k in req)
        if t + r >= min(a, b):
            raise mal
        return [{"v": [[0, 0, 0], [a, 0, 0], [a, t, 0], [t, t, r], [t, b, 0], [0, b, 0]]}]
    if tipo == "HSS":
        b, h, t = (q[k] for k in req)
        re = num(p.get("r_ext", 2 * t), f"{donde}.r_ext")
        if re < 0 or 2 * max(re, t) >= min(b, h):
            raise mal
        return [rect(b, h, re), rect(b - 2 * t, h - 2 * t, max(re - t, 0.0))]
    if tipo == "CHS":
        if 2 * q["t"] >= q["D"]:
            raise mal
        return [{"c": [0, 0, q["D"]]}, {"c": [0, 0, q["D"] - 2 * q["t"]]}]
    return [rect(q["b"], q["t"])]


def esquina(p0, p, p1, donde="contorno"):
    """Redondeo del vértice p: (tangente de entrada, punto medio, tangente de salida), o None."""
    r = p[2]
    if r <= 0:
        return None
    a, b = unit([p0[0] - p[0], p0[1] - p[1]], donde), unit([p1[0] - p[0], p1[1] - p[1]], donde)
    medio = math.acos(max(-1.0, min(1.0, dot(a, b)))) / 2
    if not 1e-3 < medio < math.pi / 2 - 1e-3:
        raise ErrorDatos(f"{donde}: vértice con radio entre lados alineados")
    k = r / math.tan(medio)
    if k > min(math.dist(p[:2], p0[:2]), math.dist(p[:2], p1[:2])) + EPS:
        raise ErrorDatos(f"{donde}: radio {r:g} demasiado grande")
    bis = unit([a[0] + b[0], a[1] + b[1]])
    m = r / math.sin(medio) - r
    return ([p[0] + k * a[0], p[1] + k * a[1]], [p[0] + m * bis[0], p[1] + m * bis[1]],
            [p[0] + k * b[0], p[1] + k * b[1]], medio)


def poligono(lazo, donde="contorno"):
    """Contorno discretizado, para área, centroide y cuerdas."""
    if "c" in lazo:
        x, y, d = lazo["c"]
        return [[x + d / 2 * math.cos(i * math.pi / 180), y + d / 2 * math.sin(i * math.pi / 180)] for i in range(360)]
    vs, out = lazo["v"], []
    for i, p in enumerate(vs):
        e = esquina(vs[i - 1], p, vs[(i + 1) % len(vs)], donde)
        if not e:
            out.append(p[:2])
            continue
        ta, m, tb, medio = e
        bis = unit([m[0] - p[0], m[1] - p[1]])
        c = [p[0] + p[2] / math.sin(medio) * bis[0], p[1] + p[2] / math.sin(medio) * bis[1]]
        g0 = math.atan2(ta[1] - c[1], ta[0] - c[0])
        dg = (math.atan2(tb[1] - c[1], tb[0] - c[0]) - g0 + math.pi) % (2 * math.pi) - math.pi
        out += [[c[0] + p[2] * math.cos(g0 + dg * j / 24), c[1] + p[2] * math.sin(g0 + dg * j / 24)] for j in range(25)]
    return out


def area_centro(sec, donde="contorno"):
    A = X = Y = 0.0
    for n, lazo in enumerate(sec):
        pg = poligono(lazo, donde)
        a = x = y = 0.0
        for p, q in zip(pg, pg[1:] + pg[:1]):
            k = p[0] * q[1] - q[0] * p[1]
            a, x, y = a + k / 2, x + (p[0] + q[0]) * k / 6, y + (p[1] + q[1]) * k / 6
        s = (1 if a > 0 else -1) * (1 if n == 0 else -1)
        A, X, Y = A + s * a, X + s * x, Y + s * y
    if A <= EPS:
        raise ErrorDatos(f"{donde}: área nula")
    return A, [X / A, Y / A]


def cuerda(sec, eje, pos, lo, hi):
    """Material que cruza una recta paralela a 'eje' en la coordenada 'pos', dentro de [lo, hi]."""
    e = 0 if eje == "u" else 1
    cortes = []
    pos += 1e-7
    for lazo in sec:
        pg = poligono(lazo)
        for p, q in zip(pg, pg[1:] + pg[:1]):
            a, b = p[1 - e], q[1 - e]
            if (a > pos) != (b > pos):
                cortes.append(p[e] + (pos - a) / (b - a) * (q[e] - p[e]))
    cortes.sort()
    return sum(max(0.0, min(b, hi) - max(a, lo)) for a, b in zip(cortes[::2], cortes[1::2]))


# --- Piezas ------------------------------------------------------------------
def extremo(m, lado, L, donde):
    """Plano de corte (punto sobre el eje s, pendiente por u y v se resuelve después)."""
    e = m.get(lado, {})
    campos(e, f"{donde}.{lado}", (), ("retiro", "plano"))
    if "plano" in e:
        if "retiro" in e:
            raise ErrorDatos(f"{donde}.{lado}: usar 'retiro' o 'plano', no ambos")
        campos(e["plano"], f"{donde}.{lado}.plano", ("punto", "normal"))
        return (vec(e["plano"]["punto"], f"{donde}.{lado}.plano.punto"),
                unit(vec(e["plano"]["normal"], f"{donde}.{lado}.plano.normal"), f"{donde}.{lado}.plano.normal"))
    r = num(e.get("retiro", 0), f"{donde}.{lado}.retiro")
    return r if lado == "inicio" else L - r


def miembro(m, i, perfiles, mat_def):
    donde = f"miembros[{i}]"
    campos(m, donde, ("marca", "perfil", "p0", "p1"),
           ("inicio", "fin", "giro", "insercion", "espejo", "agujeros", "material"))
    donde += f" ({m['marca']})"
    if m["perfil"] not in perfiles:
        raise ErrorDatos(f"{donde}: perfil '{m['perfil']}' no definido en 'perfiles'")
    sec = json.loads(json.dumps(perfiles[m["perfil"]]["sec"]))
    esp = m.get("espejo")
    if esp is not None:
        if esp not in ("u", "v"):
            raise ErrorDatos(f"{donde}.espejo: 'u' o 'v'")
        for lazo in sec:
            if "v" in lazo:
                for p in lazo["v"]:
                    p[0 if esp == "u" else 1] *= -1
    A, cg = area_centro(sec, donde)
    ins = m.get("insercion", "centroide")
    ins = cg if ins == "centroide" else vec(ins, f"{donde}.insercion", 2)
    p0, p1 = vec(m["p0"], f"{donde}.p0"), vec(m["p1"], f"{donde}.p1")
    U, V, W = ejes(p0, p1, num(m.get("giro", 0), f"{donde}.giro"), donde)
    L = math.dist(p0, p1)
    base = suma(suma(p0, U, -ins[0]), V, -ins[1])  # origen de la sección en s = 0

    def plano(lado):
        """s(u, v) = s0 + ku·u + kv·v"""
        e = extremo(m, lado, L, donde)
        if not isinstance(e, tuple):
            return e, 0.0, 0.0
        n = dot(e[1], W)
        if abs(n) < 0.05:
            raise ErrorDatos(f"{donde}.{lado}: el plano es casi paralelo al elemento")
        return dot(e[1], suma(e[0], base, -1)) / n, -dot(e[1], U) / n, -dot(e[1], V) / n

    puntos = [p for p in poligono(sec[0])]
    ini, fin = plano("inicio"), plano("fin")
    f = lambda c, p: c[0] + c[1] * p[0] + c[2] * p[1]
    if min(f(fin, p) - f(ini, p) for p in puntos) <= EPS:
        raise ErrorDatos(f"{donde}: los cortes de extremo se cruzan o el largo es nulo")
    s0, s1 = min(f(ini, p) for p in puntos), max(f(fin, p) for p in puntos)
    largo = s1 - s0
    cortes = [[c[0] - s0, c[1], c[2], lado] for c, lado in ((ini, "inicio"), (fin, "fin"))
              if abs(c[1]) > 1e-9 or abs(c[2]) > 1e-9]
    vol = A * (f(fin, cg) - f(ini, cg))
    caja = [min(p[k] for p in puntos) for k in (0, 1)], [max(p[k] for p in puntos) for k in (0, 1)]
    ag = []
    for j, h in enumerate(m.get("agujeros", [])):
        dh = f"{donde}.agujeros[{j}]"
        campos(h, dh, ("s", "pos", "dir", "d"), ("rango",))
        if h["dir"] not in ("u", "v"):
            raise ErrorDatos(f"{dh}.dir: 'u' o 'v'")
        e = 0 if h["dir"] == "u" else 1
        lo, hi = vec(h["rango"], f"{dh}.rango", 2) if "rango" in h else (caja[0][e], caja[1][e])
        pos, d = num(h["pos"], f"{dh}.pos"), num(h["d"], f"{dh}.d", True)
        ss = h["s"] if isinstance(h["s"], list) else [h["s"]]
        for s in ss:
            s = num(s, f"{dh}.s")
            if not d / 2 < s < largo - d / 2 or not caja[0][1 - e] + d / 2 < pos < caja[1][1 - e] - d / 2:
                raise ErrorDatos(f"{dh}: agujero en s = {s:g}, pos = {pos:g} fuera del elemento (largo {largo:.1f})")
            c = cuerda(sec, h["dir"], pos, lo, hi)
            if c <= EPS:
                raise ErrorDatos(f"{dh}: el agujero no atraviesa material")
            ag.append([s, pos, h["dir"], d, lo, hi])
            vol -= math.pi * d * d / 4 * c
    return {"marca": m["marca"], "clase": "miembro", "desc": m["perfil"], "material": m.get("material", mat_def),
            "sec": sec, "largo": largo, "z0": 0.0, "cortes": cortes, "agujeros": ag, "vol": vol,
            }, [U, V, W, suma(base, W, s0)]


def plancha(p, i, mat_def):
    donde = f"planchas[{i}]"
    campos(p, donde, ("marca", "t", "contorno", "origen"), ("u", "v", "centrada", "agujeros", "material"))
    donde += f" ({p['marca']})"
    t = num(p["t"], f"{donde}.t", True)
    U = unit(vec(p.get("u", [1, 0, 0]), f"{donde}.u"), f"{donde}.u")
    V = unit(vec(p.get("v", [0, 1, 0]), f"{donde}.v"), f"{donde}.v")
    if abs(dot(U, V)) > 1e-4:
        raise ErrorDatos(f"{donde}: 'u' y 'v' deben ser perpendiculares")
    if not isinstance(p["contorno"], list) or len(p["contorno"]) < 3:
        raise ErrorDatos(f"{donde}.contorno: al menos 3 vértices [u, v] o [u, v, r]")
    vs = [vec(c + [0] if isinstance(c, list) and len(c) == 2 else c, f"{donde}.contorno") for c in p["contorno"]]
    sec = [{"v": vs}]
    pg = poligono(sec[0], donde)
    us, ws = [c[0] for c in pg], [c[1] for c in pg]
    for j, h in enumerate(p.get("agujeros", [])):
        x, y, d = vec(h, f"{donde}.agujeros[{j}]", 3)
        num(d, f"{donde}.agujeros[{j}]", True)
        dentro = False
        for a, b in zip(pg, pg[1:] + pg[:1]):
            if (a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0]):
                dentro = not dentro
            ab = suma(b, a, -1)
            k = max(0.0, min(1.0, dot(suma([x, y], a, -1), ab) / max(dot(ab, ab), EPS)))
            if math.dist([x, y], suma(a, ab, k)) <= d / 2:
                dentro = None
                break
        if not dentro:
            raise ErrorDatos(f"{donde}.agujeros[{j}]: fuera de la plancha o cortando el borde")
        sec.append({"c": [x, y, d]})
    A, _ = area_centro(sec, donde)
    b, h = max(us) - min(us), max(ws) - min(ws)
    # Convención de compra: espesor x ancho x largo
    return {"marca": p["marca"], "clase": "plancha", "desc": f"PL {t:g}x{min(b, h):.0f}",
            "material": p.get("material", mat_def), "sec": sec, "largo": t, "corte": max(b, h),
            "z0": -t / 2 if p.get("centrada") else 0.0, "cortes": [], "agujeros": [], "vol": A * t,
            }, [U, V, cruz(U, V), vec(p["origen"], f"{donde}.origen")]


def resolver(d):
    """Piezas únicas con sus posiciones, listas para la lista de materiales y para Fusion."""
    campos(d, "raíz", ("nombre", "material"),
           ("perfiles", "miembros", "planchas", "pernos", "referencias", "contactos_permitidos"))
    perfiles, avisos = {}, []
    for n, p in d.get("perfiles", {}).items():
        sec = seccion(p, f"perfiles.{n}")
        A, _ = area_centro(sec, f"perfiles.{n}")
        perfiles[n] = {"sec": sec}
        if "kgm" in p:
            cat = num(p["kgm"], f"perfiles.{n}.kgm", True)
            if abs(A * 1000 * RHO / cat - 1) > 0.03:
                avisos.append(f"{n}: la sección modelada pesa {A * 1000 * RHO:.1f} kg/m y el catálogo dice {cat:g}. "
                              "Revisar dimensiones y radios.")
    piezas = {}

    def agregar(pz, pos):
        prev = piezas.get(pz["marca"])
        if prev is None:
            piezas[pz["marca"]] = dict(pz, pos=[pos])
            return
        clave = lambda q: json.dumps(json.loads(json.dumps({k: v for k, v in q.items() if k != "pos"}),
                                                parse_float=lambda s: round(float(s), 3) + 0.0))
        if clave(prev) != clave(pz):
            raise ErrorDatos(f"marca '{pz['marca']}' repetida con geometría distinta: usar otra marca")
        prev["pos"].append(pos)

    for i, m in enumerate(d.get("miembros", [])):
        agregar(*miembro(m, i, perfiles, d["material"]))
    for i, p in enumerate(d.get("planchas", [])):
        agregar(*plancha(p, i, d["material"]))
    for i, b in enumerate(d.get("pernos", [])):
        donde = f"pernos[{i}]"
        campos(b, donde, ("marca", "d", "largo", "dir", "puntos"))
        W = unit(vec(b["dir"], f"{donde}.dir"), donde)
        U = unit(cruz(W, [1, 0, 0] if abs(W[0]) < 0.9 else [0, 1, 0]))
        L, dd = num(b["largo"], f"{donde}.largo", True), num(b["d"], f"{donde}.d", True)
        for q in b["puntos"]:
            agregar({"marca": b["marca"], "clase": "perno", "desc": "Perno", "material": "", "sec": [{"c": [0, 0, dd]}],
                     "largo": L, "z0": -L / 2, "cortes": [], "agujeros": [], "vol": math.pi * dd * dd / 4 * L},
                    [U, cruz(W, U), W, vec(q, f"{donde}.puntos")])
    for i, r in enumerate(d.get("referencias", [])):
        donde = f"referencias[{i}]"
        campos(r, donde, ("marca", "centro", "dim"))
        x, y, z = (num(v, f"{donde}.dim", True) for v in vec(r["dim"], f"{donde}.dim"))
        agregar({"marca": r["marca"], "clase": "referencia", "desc": "Referencia", "material": "", "sec": [rect(x, y)],
                 "largo": z, "z0": -z / 2, "cortes": [], "agujeros": [], "vol": x * y * z},
                [[1, 0, 0], [0, 1, 0], [0, 0, 1], vec(r["centro"], f"{donde}.centro")])
    if not piezas:
        raise ErrorDatos("no hay miembros ni planchas")
    permit = d.get("contactos_permitidos", [])
    for par in permit:
        if not isinstance(par, list) or len(par) != 2 or any(x not in piezas for x in par):
            raise ErrorDatos(f"contactos_permitidos: {par} debe ser un par de marcas existentes")
    return {"nombre": d["nombre"], "piezas": list(piezas.values()), "permitidos": permit}, avisos


def lista(mod):
    filas = []
    for p in mod["piezas"]:
        if p["clase"] in ("miembro", "plancha"):
            kg = p["vol"] * RHO
            filas.append([p["marca"], len(p["pos"]), p["desc"], p["material"], p.get("corte", p["largo"]), kg, kg * len(p["pos"])])
    return filas


def main(argv=None):
    for f in (sys.stdout, sys.stderr):
        if hasattr(f, "reconfigure"):
            f.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Estructura de acero desde JSON")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("lista", help="lista de materiales")
    s.add_argument("datos")
    s.add_argument("--csv")
    s = sub.add_parser("script", help="genera el script para Fusion 360")
    s.add_argument("datos")
    s.add_argument("-o", "--salida", required=True)
    a = ap.parse_args(argv)
    try:
        with open(a.datos, encoding="utf-8") as f:
            mod, avisos = resolver(json.load(f))
        for w in avisos:
            print("AVISO: " + w, file=sys.stderr)
        filas = lista(mod)
        total = sum(f[6] for f in filas)
        if a.cmd == "script":
            texto = json.dumps(mod, ensure_ascii=False, sort_keys=True)
            plantilla = os.path.join(os.path.dirname(os.path.abspath(__file__)), "armar_fusion.py")
            with open(plantilla, encoding="utf-8") as f:
                cuerpo = f.read()
            huella = hashlib.sha256((texto + cuerpo).encode()).hexdigest()[:16]
            with open(a.salida, "w", encoding="utf-8", newline="\n") as f:
                f.write(cuerpo.replace('MODELO = None', f'MODELO = json.loads({texto!r})')
                        .replace('HUELLA = ""', f'HUELLA = "{huella}"'))
            print(f"{a.salida}: {len(mod['piezas'])} marcas, {sum(len(p['pos']) for p in mod['piezas'])} piezas, {total:.1f} kg de acero")
            return 0
        print(f"# {mod['nombre']}: lista de materiales\n")
        print("| Marca | Cant. | Perfil | Material | Largo (mm) | kg c/u | kg total |\n|---|---|---|---|---|---|---|")
        for f in filas:
            print(f"| {f[0]} | {f[1]} | {f[2]} | {f[3]} | {f[4]:.1f} | {f[5]:.2f} | {f[6]:.1f} |")
        print(f"\nTotal: {total:.1f} kg, sin soldadura ni pernos.")
        pernos = [p for p in mod["piezas"] if p["clase"] == "perno"]
        if pernos:
            print("\nPernos: " + "; ".join(f"{len(p['pos'])} × {p['marca']}" for p in pernos))
        if a.csv:
            with open(a.csv, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["Marca", "Cantidad", "Perfil", "Material", "Largo mm", "kg unitario", "kg total"])
                w.writerows([x[:4] + [f"{v:.2f}".replace(".", ",") for v in x[4:]] for x in filas])
        return 0
    except (ErrorDatos, OSError, json.JSONDecodeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
