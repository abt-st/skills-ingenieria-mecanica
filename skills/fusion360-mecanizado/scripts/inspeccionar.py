# Inspección del diseño activo. Ejecutar con readOnly: true.
import adsk.core
import adsk.fusion


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(app.activeProduct)
    if not design:
        raise RuntimeError("Activa el espacio de trabajo Diseño y un documento de diseño.")

    print(f"Documento: {app.activeDocument.name}")
    print("Parámetros de usuario:")
    for p in design.userParameters:
        print(f"  {p.name} = {p.expression}  ({p.comment})")

    print("Cuerpos (mm, cm3, kg):")
    for comp in design.allComponents:
        for b in comp.bRepBodies:
            lo, hi = b.boundingBox.minPoint, b.boundingBox.maxPoint
            dims = " x ".join(f"{(h - l) * 10:.3f}" for l, h in ((lo.x, hi.x), (lo.y, hi.y), (lo.z, hi.z)))
            props = b.physicalProperties
            mat = b.material.name if b.material else "sin material"
            print(f"  {comp.name}/{b.name}: {dims} | V={props.volume:.4f} | m={props.mass:.4f} | {mat}")

    print("Croquis sin restringir del todo:")
    for comp in design.allComponents:
        for s in comp.sketches:
            if not s.isFullyConstrained:
                print(f"  {comp.name}/{s.name}")

    if design.designType != adsk.fusion.DesignTypes.ParametricDesignType:
        print("Diseño directo: sin cronología.")
        return
    healthy = adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState
    timeline = design.timeline
    bad = [i for i in (timeline.item(n) for n in range(timeline.count)) if i.healthState != healthy]
    print(f"Cronología: {timeline.count} elementos, {len(bad)} no correctos")
    for i in bad:
        print(f"  {i.name}: {i.errorOrWarningMessage}")
