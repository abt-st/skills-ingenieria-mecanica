# Plantilla del modelo. No ejecutar directamente: estructura.py la completa con los datos.
# Crea un documento NUEVO con un componente por marca. Si el tiempo no alcanza, imprime
# PENDIENTE: volver a ejecutar el mismo script para continuar en el mismo documento.
import json
import math
import time

import adsk.core
import adsk.fusion

MODELO = None
HUELLA = ""
TOPE_S = 18
P = adsk.core.Point3D.create
V = adsk.core.Vector3D.create


def cm(x):
    return x / 10


def curva_fija(c):
    c.isFixed = True


def dibujar(sk, lazo):
    if "c" in lazo:
        x, y, d = lazo["c"]
        curva_fija(sk.sketchCurves.sketchCircles.addByCenterRadius(P(cm(x), cm(y), 0), cm(d / 2)))
        return
    vs = lazo["v"]
    puntos = []  # por vértice: (entrada, medio, salida); sin radio, entrada = salida
    for i, p in enumerate(vs):
        a, b, r = vs[i - 1], vs[(i + 1) % len(vs)], p[2]
        if r <= 0:
            puntos.append((p[:2], None, p[:2]))
            continue
        la, lb = math.dist(a[:2], p[:2]), math.dist(b[:2], p[:2])
        ua, ub = [(a[k] - p[k]) / la for k in (0, 1)], [(b[k] - p[k]) / lb for k in (0, 1)]
        medio = math.acos(max(-1, min(1, ua[0] * ub[0] + ua[1] * ub[1]))) / 2
        k, m = r / math.tan(medio), r / math.sin(medio) - r
        bis = [ua[0] + ub[0], ua[1] + ub[1]]
        n = math.hypot(*bis)
        puntos.append(([p[j] + k * ua[j] for j in (0, 1)], [p[j] + m * bis[j] / n for j in (0, 1)],
                       [p[j] + k * ub[j] for j in (0, 1)]))
    lineas, arcos = sk.sketchCurves.sketchLines, sk.sketchCurves.sketchArcs
    q = lambda c: P(cm(c[0]), cm(c[1]), 0)
    for i, (_, _, sale) in enumerate(puntos):
        entra = puntos[(i + 1) % len(puntos)][0]
        if math.dist(sale, entra) > 1e-6:
            curva_fija(lineas.addByTwoPoints(q(sale), q(entra)))
    for entra, medio, sale in puntos:
        if medio:
            curva_fija(arcos.addByThreePoints(q(entra), q(medio), q(sale)))


def herramientas(pz):
    """Cilindros para agujeros y cajas para cortes inclinados, en coordenadas de la pieza."""
    tbm = adsk.fusion.TemporaryBRepManager.get()
    out = []
    for s, pos, eje, d, lo, hi in pz["agujeros"]:
        lo, hi = lo - 1, hi + 1
        a, b = ((lo, pos), (hi, pos)) if eje == "u" else ((pos, lo), (pos, hi))
        out.append(tbm.createCylinderOrCone(P(cm(a[0]), cm(a[1]), cm(s)), cm(d / 2),
                                            P(cm(b[0]), cm(b[1]), cm(s)), cm(d / 2)))
    lado = 4 * (pz["largo"] + max(abs(c) for l in pz["sec"] for v in l.get("v", [l.get("c")]) for c in v))
    for s0, ku, kv, extremo in pz["cortes"]:
        n = math.sqrt(1 + ku * ku + kv * kv)
        sg = -1 if extremo == "inicio" else 1  # hacia fuera de la pieza
        w = [-ku / n * sg, -kv / n * sg, sg / n]
        h = math.hypot(w[0], w[2])
        u = [w[2] / h, 0, -w[0] / h] if h > 1e-9 else [1, 0, 0]
        v = [w[1] * u[2] - w[2] * u[1], w[2] * u[0] - w[0] * u[2], w[0] * u[1] - w[1] * u[0]]
        c = [w[0] * lado / 2, w[1] * lado / 2, s0 + w[2] * lado / 2]
        out.append(tbm.createBox(adsk.core.OrientedBoundingBox3D.create(
            P(*[cm(x) for x in c]), V(*u), V(*v), cm(lado), cm(lado), cm(lado))))
    return out


def modelar(comp, pz):
    ops = adsk.fusion.FeatureOperations
    sk = comp.sketches.add(comp.xYConstructionPlane)
    sk.name = "Sección"
    sk.isComputeDeferred = True
    for lazo in pz["sec"]:
        dibujar(sk, lazo)
    for q in sk.sketchPoints:
        if q != sk.originPoint:
            q.isFixed = True
    sk.isComputeDeferred = False
    perfil = max(sk.profiles, key=lambda p: p.profileLoops.count)
    if perfil.profileLoops.count != len(pz["sec"]):
        raise RuntimeError(f"{pz['marca']}: el croquis no cierra como se esperaba.")
    ext = comp.features.extrudeFeatures
    ent = ext.createInput(perfil, ops.NewBodyFeatureOperation)
    valor = adsk.core.ValueInput.createByString
    if pz["z0"]:
        ent.startExtent = adsk.fusion.OffsetStartDefinition.create(valor(f"{pz['z0']:.6f} mm"))
    ent.setDistanceExtent(False, valor(f"{pz['largo']:.6f} mm"))
    f = ext.add(ent)
    f.name = "Largo" if pz["clase"] == "miembro" else "Espesor"
    cuerpo = f.bodies.item(0)
    tools = herramientas(pz)
    if tools:
        bf = comp.features.baseFeatures.add()
        bf.name = "Herramientas de corte"
        bf.startEdit()
        for t in tools:
            comp.bRepBodies.add(t, bf)
        bf.finishEdit()
        col = adsk.core.ObjectCollection.create()
        for b in bf.bodies:
            col.add(b)
        ent = comp.features.combineFeatures.createInput(cuerpo, col)
        ent.operation = ops.CutFeatureOperation
        comp.features.combineFeatures.add(ent).name = "Agujeros y cortes"
    if comp.bRepBodies.count != 1:
        raise RuntimeError(f"{pz['marca']}: quedaron {comp.bRepBodies.count} cuerpos; se esperaba 1.")
    comp.bRepBodies.item(0).name = pz["marca"]


def matriz(pos):
    u, v, w, o = pos
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(P(*[cm(x) for x in o]), V(*u), V(*v), V(*w))
    return m


def acero(app):
    for lib in app.materialLibraries:
        for n in ("Steel", "Acero"):
            m = lib.materials.itemByName(n)
            if m:
                return m
    return None


def revisar(design, inicio):
    root = design.rootComponent
    print("Marca: cantidad, volumen modelo / calculado (cm3)")
    masa = malos = 0
    for pz in MODELO["piezas"]:
        comp = design.allComponents.itemByName(pz["marca"])
        n = root.allOccurrencesByComponent(comp).count
        v, e = comp.bRepBodies.item(0).physicalProperties.volume, pz["vol"] / 1000
        ok = n == len(pz["pos"]) and abs(v - e) <= 0.002 * e
        malos += not ok
        if pz["clase"] in ("miembro", "plancha"):
            masa += n * v * 7.85e-3
        print(f"  {pz['marca']}: {n}, {v:.2f} / {e:.2f}{'' if ok else '  <-- REVISAR'}")
    print(f"Acero a 7850 kg/m3: {masa:.1f} kg")
    sanos = adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState
    tl = design.timeline
    for i in range(tl.count):
        if tl.item(i).healthState != sanos:
            malos += 1
            print(f"  Cronología: {tl.item(i).name}: {tl.item(i).errorOrWarningMessage}")
    if time.time() - inicio > TOPE_S:
        print("PENDIENTE: falta el análisis de interferencias. Ejecutar de nuevo el mismo script.")
        return
    todos = adsk.core.ObjectCollection.create()
    for o in root.occurrences:
        todos.add(o)
    permit = {frozenset(p) for p in MODELO["permitidos"]}
    choques = []
    if todos.count > 1:
        res = design.analyzeInterference(design.createInterferenceInput(todos))
        for r in res:
            par = [e.parentComponent.name if e.objectType == adsk.fusion.BRepBody.classType() else e.component.name
                   for e in (r.entityOne, r.entityTwo)]
            vol = r.interferenceBody.volume if r.interferenceBody else 0
            if vol > 1e-4 and frozenset(par) not in permit:
                choques.append((vol, par))
    print(f"Interferencias: {len(choques)}")
    for vol, par in sorted(choques, reverse=True)[:30]:
        print(f"  {par[0]} con {par[1]}: {vol:.3f} cm3")
    print("TERMINADO: " + ("sin observaciones" if not malos and not choques else "HAY OBSERVACIONES"))


def run(_context: str):
    inicio = time.time()
    if MODELO is None:
        raise RuntimeError("Plantilla sin datos: generar el script con estructura.py")
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    marca = design.attributes.itemByName("estructura", "huella") if design else None
    if not marca or marca.value != HUELLA:
        app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        root = design.rootComponent
        if root.bRepBodies.count or root.occurrences.count:
            raise RuntimeError("El documento nuevo no está vacío: reiniciar Fusion.")
        if design.designIntent == adsk.fusion.DesignIntentTypes.PartDesignIntentType:
            design.designIntent = adsk.fusion.DesignIntentTypes.HybridDesignIntentType
        design.attributes.add("estructura", "huella", HUELLA)
        print("Documento nuevo.")
    root = design.rootComponent
    marcas = {pz["marca"] for pz in MODELO["piezas"]}
    for c in design.allComponents:
        if c != root and c.name not in marcas:
            raise RuntimeError(f"Componente ajeno o a medio hacer: {c.name}. Cerrar este documento y ejecutar de nuevo.")
    mat = acero(app)
    if not mat:
        print("AVISO: no se encontró el material Steel/Acero; asignarlo a mano.")
    for pz in MODELO["piezas"]:
        comp = design.allComponents.itemByName(pz["marca"])
        hechas = root.allOccurrencesByComponent(comp).count if comp else 0
        for pos in pz["pos"][hechas:]:
            if time.time() - inicio > TOPE_S:
                print(f"PENDIENTE: detenido en {pz['marca']}. Ejecutar de nuevo el mismo script.")
                return
            if comp:
                root.occurrences.addExistingComponent(comp, matriz(pos))
                continue
            comp = root.occurrences.addNewComponent(matriz(pos)).component
            modelar(comp, pz)
            comp.name = pz["marca"]  # al final: una marca con nombre está completa
            if pz["clase"] == "referencia":
                comp.opacity = 0.35
            else:
                comp.description = f"{pz['desc']} {pz['material']}".strip()
                if mat:
                    comp.material = mat
    app.activeViewport.fit()
    revisar(design, inicio)
