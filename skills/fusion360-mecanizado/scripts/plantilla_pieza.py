# Plantilla: placa fresada con cajera y cuatro agujeros pasantes, en un documento NUEVO.
# Origen en la esquina inferior; Z hacia el husillo. Adaptar PARAMS y las operaciones.
import math

import adsk.core
import adsk.fusion

PARAMS = [
    ("largo", 100, "Largo en X"),
    ("ancho", 60, "Ancho en Y"),
    ("espesor", 12, "Espesor en Z"),
    ("cajera_margen", 20, "Distancia del borde a la cajera"),
    ("cajera_prof", 6, "Profundidad de la cajera"),
    ("cajera_radio", 5.5, "Radio de esquina, para fresa D10"),
    ("agujero_d", 9, "Agujero pasante para M8"),
    ("agujero_borde", 10, "Centro del agujero al borde"),
]


def distancia(sk, a, b, horizontal, expr):
    o = adsk.fusion.DimensionOrientations
    pos = o.HorizontalDimensionOrientation if horizontal else o.VerticalDimensionOrientation
    pa, pb = a.geometry, b.geometry
    texto = adsk.core.Point3D.create((pa.x + pb.x) / 2 + 0.5, (pa.y + pb.y) / 2 + 0.5, 0)
    sk.sketchDimensions.addDistanceDimension(a, b, pos, texto).parameter.expression = expr


def rectangulo(sk, x0, y0, x1, y1):
    pt = adsk.core.Point3D.create
    lineas = sk.sketchCurves.sketchLines.addTwoPointRectangle(pt(x0, y0, 0), pt(x1, y1, 0))
    gc = sk.geometricConstraints
    if not sk.isFullyConstrained and gc.count == 0:
        for n, linea in enumerate(lineas):
            (gc.addHorizontal if n % 2 == 0 else gc.addVertical)(linea)
    return lineas


def extruir(comp, perfiles, dist, operacion, nombre):
    ext = comp.features.extrudeFeatures.addSimple(
        perfiles, adsk.core.ValueInput.createByString(dist), operacion)
    ext.name = nombre
    return ext


def run(_context: str):
    app = adsk.core.Application.get()
    app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    design = adsk.fusion.Design.cast(app.activeProduct)
    root = design.rootComponent
    if root.bRepBodies.count or root.sketches.count:
        raise RuntimeError("El documento nuevo no está vacío: reiniciar Fusion.")
    por_texto = adsk.core.ValueInput.createByString
    ops = adsk.fusion.FeatureOperations
    for nombre, mm, nota in PARAMS:
        design.userParameters.add(nombre, por_texto(f"{mm} mm"), "mm", nota)
    cm = {nombre: mm / 10 for nombre, mm, _ in PARAMS}
    L, A, E = cm["largo"], cm["ancho"], cm["espesor"]
    M, P, R = cm["cajera_margen"], cm["cajera_prof"], cm["cajera_radio"]
    D, B = cm["agujero_d"], cm["agujero_borde"]

    # Volumen principal
    sk = root.sketches.add(root.xYConstructionPlane)
    sk.name = "Contorno"
    r = rectangulo(sk, 0, 0, L, A)
    if r.item(0).startSketchPoint != sk.originPoint:
        sk.geometricConstraints.addCoincident(r.item(0).startSketchPoint, sk.originPoint)
    distancia(sk, r.item(0).startSketchPoint, r.item(0).endSketchPoint, True, "largo")
    distancia(sk, r.item(1).startSketchPoint, r.item(1).endSketchPoint, False, "ancho")
    cuerpo = extruir(root, sk.profiles.item(0), "espesor", ops.NewBodyFeatureOperation, "Bruto").bodies.item(0)
    cuerpo.name = "Placa"

    # Plano superior desplazado: conserva los ejes X e Y del modelo
    pin = root.constructionPlanes.createInput()
    pin.setByOffset(root.xYConstructionPlane, por_texto("espesor"))
    sup = root.constructionPlanes.add(pin)
    sup.name = "Cara superior"

    # Cajera
    sk = root.sketches.add(sup)
    sk.name = "Cajera"
    r = rectangulo(sk, M, M, L - M, A - M)
    p0 = r.item(0).startSketchPoint
    distancia(sk, sk.originPoint, p0, True, "cajera_margen")
    distancia(sk, sk.originPoint, p0, False, "cajera_margen")
    distancia(sk, p0, r.item(0).endSketchPoint, True, "largo - 2 * cajera_margen")
    distancia(sk, r.item(1).startSketchPoint, r.item(1).endSketchPoint, False, "ancho - 2 * cajera_margen")
    cajera = extruir(root, sk.profiles.item(0), "-cajera_prof", ops.CutFeatureOperation, "Cajera")

    # Agujeros en los vértices de un rectángulo de construcción. Acotar cada centro
    # desde el origen repite cotas entre agujeros alineados y Fusion lo rechaza.
    sk = root.sketches.add(sup)
    sk.name = "Agujeros"
    r = rectangulo(sk, B, B, L - B, A - B)
    p0 = r.item(0).startSketchPoint
    distancia(sk, sk.originPoint, p0, True, "agujero_borde")
    distancia(sk, sk.originPoint, p0, False, "agujero_borde")
    distancia(sk, p0, r.item(0).endSketchPoint, True, "largo - 2 * agujero_borde")
    distancia(sk, r.item(1).startSketchPoint, r.item(1).endSketchPoint, False, "ancho - 2 * agujero_borde")
    circulos = []
    for linea in r:
        linea.isConstruction = True
        circulos.append(sk.sketchCurves.sketchCircles.addByCenterRadius(linea.startSketchPoint, D / 2))
    sk.sketchDimensions.addDiameterDimension(
        circulos[0], adsk.core.Point3D.create(B + D, B + D, 0)).parameter.expression = "agujero_d"
    for c in circulos[1:]:
        sk.geometricConstraints.addEqual(circulos[0], c)
    perfiles = adsk.core.ObjectCollection.create()
    for p in sk.profiles:
        perfiles.add(p)
    extruir(root, perfiles, "-espesor", ops.CutFeatureOperation, "Agujeros pasantes")

    # Radios: aristas verticales de la cajera, localizadas por geometría
    aristas = adsk.core.ObjectCollection.create()
    vistas = set()
    for cara in cajera.sideFaces:
        for a in cara.edges:
            p, q = a.startVertex.geometry, a.endVertex.geometry
            if abs(p.x - q.x) < 1e-6 and abs(p.y - q.y) < 1e-6 and a.tempId not in vistas:
                vistas.add(a.tempId)
                aristas.add(a)
    if aristas.count != 4:
        raise RuntimeError(f"Se esperaban 4 aristas de cajera y hay {aristas.count}.")
    fin = root.features.filletFeatures.createInput()
    fin.edgeSetInputs.addConstantRadiusEdgeSet(aristas, por_texto("cajera_radio"), False)
    root.features.filletFeatures.add(fin).name = "Radios de cajera"

    # Comprobación contra el cálculo a mano (cm3)
    esperado = (L * A * E
                - ((L - 2 * M) * (A - 2 * M) - (4 - math.pi) * R ** 2) * P
                - 4 * math.pi * D ** 2 / 4 * E)
    real = cuerpo.physicalProperties.volume
    print(f"Volumen: modelo {real:.4f} cm3, a mano {esperado:.4f} cm3")
    if abs(real - esperado) > 0.001 * esperado:
        raise RuntimeError("El volumen no coincide con el cálculo.")
