---
name: fusion360-estructuras
description: Modela en Autodesk Fusion 360 estructuras de acero (marcos, soportes, plataformas, bastidores, arriostramientos) a partir de un archivo de datos, con perfiles W, C, L, HSS y tubo, planchas, cartelas, agujeros y pernos, un componente por marca, lista de materiales, largos de corte, masa e interferencias. Usar cuando el usuario pida modelar una estructura, un marco, un soporte o un bastidor soldado o apernado en Fusion, o su lista de materiales o de corte.
---

# Fusion 360 para estructuras de acero

Responder en español. Cotas en mm, masas en kg.

La fuente del modelo es un **JSON**, no el documento de Fusion. Para cambiar la estructura se edita el JSON y se genera un modelo nuevo; así modelo, largos y masas salen siempre de los mismos datos.

## 0. Antes de modelar

1. Leer la memoria y los criterios del proyecto, si existen. **Prevalecen sobre esta skill.**
2. Reunir en una sola ronda lo que falte: ejes y niveles, perfiles y su origen, tipo de conexión, apoyos, interferencias conocidas (equipo, hormigón, accesos).
3. Esta skill **modela, no calcula**. Los perfiles vienen de un cálculo o se marcan como supuesto. Conexiones apernadas y gramiles: `conexiones-apernadas`. Piezas mecanizadas: `fusion360-mecanizado`.

## 1. Flujo

1. **Datos.** Copiar `scripts/ejemplo.json` a la carpeta del proyecto y adaptarlo. Leer `references/datos.md` antes de escribirlo: define ejes locales, inserción y cortes.
   - Dimensiones de perfiles: del catálogo o la norma. Poner `kgm` con la masa de catálogo; el script avisa si la sección difiere más de 3 %.
2. **Lista de materiales**, sin Fusion:
   ```bash
   python scripts/estructura.py lista estructura.json --csv lista.csv
   ```
   Comparar la masa total con el peso propio del cálculo antes de seguir.
3. **Generar el script:**
   ```bash
   python scripts/estructura.py script estructura.json -o modelo_fusion.py
   ```
4. **Ejecutar** el contenido completo de `modelo_fusion.py` con `fusion_mcp_execute` (`featureType: "script"`). Crea un **documento nuevo**; no modifica los abiertos.
   - Si imprime `PENDIENTE`, ejecutar otra vez el mismo script con ese documento activo: continúa donde quedó.
   - Si da un error a mitad de camino, cerrar ese documento sin guardar (con acuerdo del usuario) y ejecutar de nuevo.
5. **Revisar la salida:** debe terminar en `TERMINADO: sin observaciones`. Compara cantidad y volumen de cada marca con el cálculo, y busca interferencias.
6. **Mirar el modelo:** capturas isométrica, frontal y lateral, y acercamientos a las conexiones. Los números no detectan una pieza girada o al lado equivocado.

## 2. Interferencias

- Pernos incluidos como vástagos: si un agujero no coincide con su perno, aparece como interferencia. Por eso conviene modelarlos en toda unión apernada.
- Caras en contacto no cuentan.
- Corregir en los datos (retiro, corte, posición). Usar `contactos_permitidos` solo para traslapes intencionales, y mencionarlos en la entrega.
- Equipos y hormigón: agregarlos en `referencias` para detectar choques. No entran en la lista de materiales.

## 3. Criterios de modelado

- **Una marca = una pieza de taller.** Piezas iguales comparten marca y componente. Dos piezas en espejo son marcas distintas.
- Los puntos `p0` y `p1` van en los ejes de trabajo; los extremos se ajustan con `retiro` o `plano`, no moviendo los puntos.
- En ángulos apernados, poner el **gramil** sobre el eje de trabajo mediante `insercion`.
- Diagonal soldada a una columna: cortar con el `plano` de la cara de la columna. No dejar perfiles atravesados.
- Dejar holgura de montaje entre el extremo de la diagonal y la columna, y entre viga y columna.
- Revisar que haya acceso para la llave y para soldar.

## 4. Entrega

- **No guardar sin petición expresa.** Sugerir nombre y dejar que el usuario guarde.
- Exportar STEP, si lo piden, con un script:
  ```python
  em = design.exportManager
  em.execute(em.createSTEPExportOptions(ruta, design.rootComponent))
  ```
- No crear planos por API: puede colgar Fusion. Hacerlos en el entorno Dibujo; la lista de piezas toma los nombres de las marcas.
- Resumen: masa total, lista de materiales, interferencias, supuestos y pendientes. Guardar el JSON y el script junto al proyecto.

## Límites

- Miembros rectos, con extremos rectos o cortados por un plano. Sin destajes (copes), boca de pescado en tubos, contraflecha ni perfiles curvos.
- Alas de perfiles C y L de espesor constante; sin redondeo en las puntas.
- Agujeros redondos; sin ovalados.
- No modela soldaduras, cabezas de perno, tuercas ni golillas, ni las cuenta en la masa.
- Los largos son teóricos: no incluyen sobremedida de corte, separación de raíz ni optimización de barras.

Pruebas: `python -m unittest test_estructura` desde `scripts/`.
