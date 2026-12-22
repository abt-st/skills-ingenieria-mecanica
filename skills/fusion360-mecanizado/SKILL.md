---
name: fusion360-mecanizado
description: Método para modelar en Autodesk Fusion 360 piezas fabricadas por mecanizado (fresado, torneado, taladrado) mediante el conector MCP oficial. Usar cuando el usuario pida diseñar, modelar, modificar o revisar en Fusion una pieza mecanizada, placa, eje, buje, soporte o alojamiento, o preparar un modelo para taller o CNC.
---

# Fusion 360 para piezas mecanizadas

Responder en español. Cotas en mm.

## 0. Antes de tocar el modelo

1. Si el proyecto tiene memoria técnica o normas propias (`CLAUDE.md`, `memoria/00_INDICE.md`), leerlas primero. **Prevalecen sobre esta skill.**
2. Usar solo las herramientas que aparezcan en la sesión. Conector oficial:
   - `fusion_mcp_read`: documentos, capturas y documentación de la API.
   - `fusion_mcp_execute`: scripts (`featureType: "script"`) y documentos.
   - `fusion_mcp_update`: deshacer y rehacer.
3. Comprobar qué documento está activo y ejecutar `scripts/inspeccionar.py` con `readOnly: true`.
4. Pieza nueva: **siempre en un documento nuevo**, aunque el abierto parezca vacío. Pieza existente: confirmar con el usuario qué documento se modifica.

## 1. Datos de partida

Reunir lo que falte en una sola ronda de preguntas:

- Función, cargas e interfaces con otras piezas.
- Material y formato en bruto (placa, barra, tubo).
- Proceso: fresado de 3 ejes, torno o ambos. Cantidad de piezas.
- Ajustes, roscas y superficies funcionales.

No inventar cotas funcionales. Marcar como **supuesto** todo valor estimado.

Cálculos y revisiones, si están instaladas: `machine-element-sizing` (pernos, ejes, rodamientos), `tolerance-stackup` (cadenas de cotas), `dfm-review` (fabricabilidad), `drawing-gdt-review` (planos).

## 2. Unidades

- La API trabaja en **centímetros**: 5 mm = `0.5`. Volumen en cm³, masa en kg, ángulos en radianes.
- Preferir expresiones con unidad: `ValueInput.createByString("5 mm")` o el nombre de un parámetro.
- Tras la primera extrusión, medir el sólido. Un factor 10 indica confusión entre mm y cm.

## 3. Origen y orientación

- **Fresado:** origen en una esquina de la pieza, sobre las caras de referencia. Z hacia arriba, hacia el husillo.
- **Torneado:** eje de la pieza sobre un eje del sistema; origen en la cara de referencia. Perfil en medio plano y revolución.
- Las cotas nacen de las caras de referencia (datums), las mismas que usará el taller.
- En croquis sobre XZ, la Y del croquis puede apuntar a −Z. Comprobar con una medida en el primer croquis vertical.

## 4. Orden de modelado

1. Parámetros de usuario con nombre y comentario.
2. Volumen principal, partiendo del bruto.
3. Cajeras, ranuras y escalones.
4. Agujeros y roscas.
5. Radios interiores.
6. Chaflanes y rotura de aristas, al final.

Reglas:

- Croquis totalmente restringidos y acotados con parámetros. Base: `scripts/plantilla_pieza.py`.
- Nombrar cuerpos, croquis y operaciones.
- Tras cada operación cambian caras y aristas: buscarlas de nuevo por geometría (posición, dirección, radio), nunca por un índice recordado.
- Piezas distintas, cuerpos o componentes distintos. Un documento de tipo pieza admite un solo componente: crear ahí los cuerpos en `rootComponent`.
- **Pedir confirmación antes de combinar, cortar o borrar cuerpos que ya existían.**

## 5. Diseño para mecanizado

Leer `references/reglas_mecanizado.md` antes de fijar radios, profundidades, espesores, roscas o tolerancias. Lo esencial:

- Toda esquina interior vertical lleva radio, algo mayor que el de la fresa.
- Cajeras poco profundas y paredes gruesas: menos vibración y menos coste.
- Agujeros y roscas de medida estándar.
- Mínimo número de volteos: agrupar operaciones en una o dos caras.
- Tolerancia ajustada solo donde la función lo exige.

Avisar al usuario de todo rasgo que obligue a electroerosión, 5 ejes, herramienta especial o rectificado.

## 6. Particularidades del conector

- El script Python define `def run(_context: str):`. La herramienta la llama: **no llamarla al final**, o se ejecuta dos veces.
- La única salida es `print()`. No capturar excepciones dentro de `run`.
- Consultas con `readOnly: true`; así funcionan incluso con un comando abierto.
- Scripts cortos, de menos de unos 25 s. Dividir el trabajo largo.
- Consultar `apiDocumentation` antes de usar una clase o método que no se conozca.
- Si aparece geometría que nadie pidió, **parar** y pedir al usuario que reinicie Fusion: el conector puede estar repitiendo un script anterior.
- Los nombres de materiales dependen del idioma: buscar "Acero" y "Steel".
- No crear planos automáticamente por API: puede colgar Fusion. El plano acotado se hace en el entorno Dibujo.

## 7. Verificación

Después de cada cambio importante:

1. `scripts/inspeccionar.py`: cronología sin errores y solo los cuerpos esperados.
2. Dimensiones y volumen frente a un **cálculo a mano**.
3. Masa con el material asignado. Sin material asignado, no dar la masa por válida.
4. Interferencias, si hay varias piezas.
5. Captura isométrica, y corte o vista adicional si hay rasgos internos.
6. Cambiar un parámetro, comprobar que regenera sin errores y devolverlo a su valor.

## 8. Entrega

- **No guardar sin petición expresa del usuario.** Exportar no equivale a guardar.
- Para el taller: **STEP** para CAM y plano PDF con tolerancias, roscas y rugosidades. El STEP no debe ser la única fuente de esa información.
- Resumen final: cotas generales, material, masa, supuestos, rasgos caros de fabricar y tareas manuales pendientes.
- Una pieza crítica para la seguridad necesita revisión de un profesional competente.
