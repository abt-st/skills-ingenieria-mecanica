---
name: conexiones-apernadas
description: Diseña y verifica conexiones apernadas de miembros en tracción (ángulos simples o dobles y planchas) a cartelas según AISC 360-22 LRFD, con gramiles, paso, distancias al borde, área neta con pernos alternados, retraso de cortante, bloque de corte y Whitmore. Usar cuando el usuario pida una conexión apernada, un gramil, el detallamiento de pernos de una diagonal o arriostramiento, una cartela apernada, o revisar perforaciones en ángulos y planchas.
---

# Conexiones apernadas

Responder en español, en mm, kN y MPa.

## Antes de calcular

1. **Leer la memoria del proyecto** (`CLAUDE.md`, carpeta `memoria/`, criterios de diseño). Si fija gramiles, pernos, D/C o normas, manda sobre esta skill.
2. **Origen del perfil.** Preguntar si no está claro: define la tabla de gramiles.
   - Importado en pulgadas: AISC tabla 1-7A.
   - Nacional (Chile): ICHA, tablas 3-1-a (ángulos) y 3-1-b (plegados).
   - **Si falta la tabla ICHA, detenerse y pedirla, o pedir el gramil estándar del proyecto. Nunca usar en su lugar un valor AISC**, aunque las alas se parezcan (100 mm no es 4").
3. **Demanda.** `Pu` mayorada LRFD. En diagonales sísmicas, la conexión se diseña para la capacidad de la diagonal según la norma sísmica, no para la fuerza del análisis.
4. **Alcance.** Ver «Límites». Si el caso queda fuera, decirlo antes de entregar números.

## Flujo

1. **Gramil**
   ```bash
   python scripts/conexion.py gramil --sistema AISC --ala 102 --perno M20
   python scripts/conexion.py gramil --sistema ICHA --ala 100 --tabla gramiles_icha.json --perno M16
   ```
   El script usa los valores tabulados; no interpola. Con `--sistema AISC` rechaza alas métricas, salvo 25 y 35 mm, que coinciden con 1" y 1⅜": en esas, confirmar el origen del perfil. El formato de la tabla ICHA está en `references/detallamiento.md`.
2. **Predimensionar.** n ≥ Pu / φRn por perno, con al menos 2 por línea. Paso 3d redondeado (75 mm en M20) y borde de 1,5d a 2d.
3. **Escribir el JSON** a partir de `scripts/ejemplo.json` y calcular:
   ```bash
   python scripts/conexion.py calcular conexion.json
   ```
4. **Iterar** sobre lo que gobierna (tabla siguiente) hasta cumplir el D/C del proyecto (`dc_max`).
5. **Entregar** con el formato de abajo. Guardar el JSON junto al cálculo para poder repetirlo.

| Gobierna | Qué cambiar primero |
|---|---|
| Corte de pernos | Más pernos o mayor diámetro; doble ángulo (2 planos) |
| Aplastamiento o desgarro | Borde en la fuerza y paso; luego espesor |
| Rotura del área neta | Más pernos en línea (sube U), menor diámetro, alternar líneas |
| Bloque de corte | Más longitud de corte: paso o cantidad de pernos |
| Whitmore | Espesor de la cartela o mayor longitud de conexión |

## Datos de entrada

- `lineas[].y`: posición **absoluta desde el talón** del ángulo (o desde un borde de la plancha). Con dos líneas, la primera va en g1 y la segunda en **g1 + g2**; g2 es la separación entre líneas, no una distancia al talón.
- `lineas[].x`: distancia desde el extremo libre del miembro. Pernos alternados: distinto `x` en cada línea.
- `cartela.borde_fuerza`: del último perno al borde de la cartela, en la dirección de la fuerza.
- `cartela.borde_lateral`: `[lado de menor y, lado de mayor y]`, de la línea extrema al borde de la cartela. Usar la menor distancia en la zona de los pernos.
- `perno.grado`: `A325N`, `A325X`, `A490N`, `A490X`, `A307` o clase ISO con sufijo (`8.8N`, `10.9X`). **N** = hilo en el plano de corte; suponer N si no se controla el largo del vástago.
- `Fy` y `Fu`: del certificado o la norma del acero. No suponerlos sin declararlo.

Opcionales:

| Campo | Efecto |
|---|---|
| `miembro.Ag`, `miembro.x_barra` | Valores de catálogo; sin ellos se calculan sin filetes |
| `miembro.k` y `perno.golilla` | Verifica que la golilla no monte sobre el filete |
| `minimos_d: {paso, borde_fuerza, borde_lateral}` | Mínimos de otra norma, en múltiplos de d (por ejemplo, la tabla 3-1 de ICHA) |
| `deslizamiento: {mu, Tb}` | Deslizamiento crítico: mu 0,30 (clase A) o 0,50 (clase B); `Tb` en kN solo si el grado no es A325 ni A490 |
| `intemperie: true` | Paso máximo para acero patinable sin pintar |

## Formato de entrega

1. Supuestos: origen del perfil, fuente del gramil, materiales, origen de `Pu`.
2. Tabla de estados límite con cláusula, φRn y D/C; indicar cuál gobierna.
3. Tabla de detallamiento con los avisos del script. No omitir ninguno.
4. Datos para el plano: diámetro y grado, agujero, gramil **acotado desde el talón**, paso, bordes y espesor de cartela.
5. Lo que queda sin verificar.

## Límites

Cubre conexiones concéntricas en tracción, con agujeros estándar, de ángulos por un ala o planchas a una cartela. No cubre:

- Pandeo de la cartela cuando la diagonal trabaja en compresión: verificarlo aparte (J4.4).
- Tracción en los pernos y efecto palanca, ni grupos excéntricos.
- Soldadura de la cartela a la estructura.
- Holgura para la llave (Manual AISC, tablas 7-15 y 7-16).
- Agujeros agrandados u ovalados.

Los resultados apoyan el cálculo; no reemplazan la revisión del ingeniero responsable. Reglas y fuentes: `references/detallamiento.md`. Pruebas: `python -m unittest test_conexion` desde `scripts/`.
