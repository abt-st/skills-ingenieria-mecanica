---
name: 3dfindit-fusion
description: Busca piezas comerciales y normalizadas en 3Dfindit (CADENAS) e inserta su modelo CAD en el diseño abierto de Fusion mediante el MCP. Úsala cuando el usuario pida encontrar, descargar, insertar o agregar a Fusion un componente de catálogo (rodamientos, tornillos, tuercas, perfiles, cilindros, motores, sensores, conectores, a manufacturer part, STEP file), mencione 3dfindit, PARTcommunity o CADENAS, o tenga un ZIP de 3dfindit por importar, aunque no nombre la skill.
---

# 3Dfindit a Fusion

Flujo asistido: tú defines la búsqueda y haces la importación; el usuario elige la pieza y pulsa Download en su navegador.

## Límite

NO consultes ni descargues de 3dfindit.com con scripts, WebFetch ni automatización del navegador. Sus [términos de uso](https://www.cadenas.com/terms-of-use/) (§12.3 vii) prohíben las búsquedas y la recolección automatizadas, y pueden bloquear la cuenta del usuario. Solo abres la página de búsqueda en su navegador. Tampoco pidas sus credenciales.

## Pasos

`<skill>` es la carpeta de este archivo.

### 1. Definir la pieza

Obtén una búsqueda corta y específica: referencia del fabricante (`SC10UU`) o norma y medida (`ISO 4762 M6x20`). Si falta una medida que cambia la pieza, dedúcela del diseño abierto o pregúntala.

Si la pieza debe encajar con algo del diseño abierto (eje, agujero, perfil), comprueba antes la medida con un script `readOnly: true` que liste los componentes. Si no encaja, avisa antes de buscar: un SC10UU es para eje de 10 mm y no sirve con barras de 12 mm.

### 2. Abrir la búsqueda

```bash
python "<skill>/scripts/fetch.py" open "SC10UU"
```

Devuelve `since`; guárdalo para el paso 3. Dile al usuario, en un solo mensaje:

- qué pieza elegir y con qué medidas configurarla;
- que inicie sesión si se lo pide;
- que elija el formato **STEP** (AP214 o AP203) y pulse Download.

### 3. Esperar la descarga

```bash
python "<skill>/scripts/fetch.py" wait --since <since>
```

Espera hasta 9 minutos: ejecútalo con un timeout de 600000 ms o en segundo plano. Para varias piezas usa `--count N`. Si el navegador guarda en otra carpeta, usa `--downloads "<carpeta>"`.

Si el ZIP ya estaba descargado, omite los pasos 2 y 3:

```bash
python "<skill>/scripts/fetch.py" extract "<ruta del zip>"
```

Ambos imprimen una lista JSON con `cad` (archivos importables, el mejor primero) y `other` (ficha técnica PDF, readme).

`No importable CAD file`: el ZIP no trae CAD compatible. A veces 3Dfindit entrega solo el PDF aunque el readme mencione el STEP. Pide al usuario que repita la descarga en STEP.

### 4. Importar en Fusion

Se importa en el documento activo. Si hay varios abiertos y no está claro cuál es el destino, compruébalo con `fusion_mcp_read` (`queryType: "document"`, `operation: "open"`) y pregunta.

Ejecuta este script con la herramienta del MCP de Fusion terminada en `fusion_mcp_execute` (`featureType: "script"`, `object.script`). Cambia solo las constantes; copia `PATH` tal cual del JSON, con sus barras dobles.

```python
import adsk.core, adsk.fusion

PATH = "C:\\ruta\\del\\json\\SC10UU.stp"
NAME = "SC10UU"
OFFSET_MM = (0, 0, 0)


def run(_context: str):
    app = adsk.core.Application.get()
    design = adsk.fusion.Design.cast(
        app.activeDocument.products.itemByProductType("DesignProductType"))
    if not design:
        raise RuntimeError("The active document is not a Fusion design")

    manager = app.importManager
    create = {
        "stp": manager.createSTEPImportOptions,
        "step": manager.createSTEPImportOptions,
        "sat": manager.createSATImportOptions,
        "smt": manager.createSMTImportOptions,
        "igs": manager.createIGESImportOptions,
        "iges": manager.createIGESImportOptions,
        "f3d": manager.createFusionArchiveImportOptions,
    }[PATH.rsplit(".", 1)[-1].lower()]

    root = design.rootComponent
    before = root.occurrences.count
    if not manager.importToTarget(create(PATH), root):
        raise RuntimeError("Import failed: " + PATH)
    added = [root.occurrences.item(i) for i in range(before, root.occurrences.count)]
    if not added:
        raise RuntimeError("Import added no component")

    if len(added) == 1:
        added[0].component.name = NAME
    if any(OFFSET_MM):
        for occ in added:
            matrix = occ.transform2
            move = adsk.core.Matrix3D.create()
            move.translation = adsk.core.Vector3D.create(*(v / 10 for v in OFFSET_MM))
            matrix.transformBy(move)
            occ.transform2 = matrix
        if design.designType == adsk.fusion.DesignTypes.ParametricDesignType:
            design.snapshots.add()

    for occ in added:
        box = occ.boundingBox
        lo, hi = box.minPoint, box.maxPoint
        size = [round((b - a) * 10, 2) for a, b in zip(lo.asArray(), hi.asArray())]
        print(occ.name, "| size mm:", size, "| min mm:", [round(v * 10, 2) for v in lo.asArray()])
```

### 5. Verificar

- Compara `size mm` con las medidas pedidas o con la ficha técnica PDF (la caja de Fusion añade unos 0,02 mm). Si no coinciden, avisa: puede ser otra variante. Deshaz con `fusion_mcp_update` (`featureType: "undo"`) solo si el usuario lo confirma.
- Mira una captura (`fusion_mcp_read`, `queryType: "screenshot"`).
- Informa del nombre del componente, sus medidas y la ruta del PDF. No guardes el documento salvo que el usuario lo pida.

Para repetir una pieza ya importada, usa `root.occurrences.addExistingComponent(component, matrix)`; importar de nuevo crea un componente duplicado.

La pieza queda en el origen, o en `OFFSET_MM`. Colócala con uniones (joints) si el usuario indica dónde va.
