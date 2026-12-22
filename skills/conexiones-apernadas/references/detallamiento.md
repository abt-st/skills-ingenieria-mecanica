# Detallamiento apernado: reglas y fuentes

## Gramil

Distancia del **talón** del ángulo al centro de los agujeros.

| Símbolo | Mide | Se usa |
|---|---|---|
| g | Talón → única línea | Una línea |
| g1 | Talón → primera línea | Dos líneas |
| g2 | Primera línea → segunda línea | Dos líneas |

La segunda línea queda a g1 + g2 del talón.

### AISC tabla 1-7A (15.ª ed.), en pulgadas

| Ala | g | g1 | g2 |
|---|---|---|---|
| 8 | 4½ | 3 | 3 |
| 7 | 4 | 2½ | 3 |
| 6 | 3½ | 2¼ | 2½ |
| 5 | 3 | 2 | 2 |
| 4 | 2½ | | |
| 3½ | 2 | | |
| 3 | 1¾ | | |
| 2½ | 1⅜ | | |
| 2 | 1⅛ | | |
| 1¾ | 1 | | |
| 1½ y 1⅜ | ⅞ | | |
| 1¼ | ¾ | | |
| 1 | ⅝ | | |

Tomada de fuentes secundarias coincidentes; confirmar en el manual. En la 14.ª ed., g2 del ala de 5" es 1¾.

### ICHA

Las tablas ICHA 3-1-a y 3-1-b tienen derechos de autor y no se incluyen. Transcribirlas del manual a un archivo propio (no publicarlo):

```json
{
  "fuente": "ICHA, edición y tabla consultadas",
  "gramiles": {
    "<ala en mm>": {"g": 0, "g1": 0, "g2": 0, "d_max": 0}
  }
}
```

`g1`, `g2` y `d_max` son opcionales; omitirlos si la tabla no los da. Antes de copiar g2, revisar en la figura si se mide desde el talón o desde la primera línea: el script espera lo segundo.

## AISC 360-22, agujeros estándar

| Perno | Agujero (mm) | Borde mínimo (mm) | 2⅔d (mm) | 3d (mm) |
|---|---|---|---|---|
| M12 | 14 | 18 | 32 | 36 |
| M16 | 18 | 22 | 43 | 48 |
| M20 | 22 | 26 | 54 | 60 |
| M22 | 24 | 28 | 59 | 66 |
| M24 | 27 | 30 | 64 | 72 |
| M27 | 30 | 34 | 72 | 81 |
| M30 | 33 | 38 | 80 | 90 |
| M36 | 39 | 46 | 96 | 108 |

- Paso mínimo 2⅔d, con distancia libre entre agujeros ≥ d; preferido 3d (J3.4).
- Borde menor que la tabla: solo si cumplen J3.11 y J4; menos de 1d requiere aprobación del ingeniero responsable (tabla J3.4M, nota [a]).
- Borde máximo: 12t y 150 mm. Paso máximo: 24t y 300 mm; acero patinable sin pintar, 14t y 180 mm (J3.6).

## Estados límite

| Estado límite | Cláusula | Expresión | φ |
|---|---|---|---|
| Corte del perno | J3.7 | Fnv·Ab por plano; ×0,833 si el patrón supera 950 mm | 0,75 |
| Aplastamiento | J3.11a | 2,4·d·t·Fu | 0,75 |
| Desgarro | J3.11a | 1,2·lc·t·Fu | 0,75 |
| Deslizamiento | J3.9 | μ·Du·hf·Tb·ns, con Du = 1,13 y hf = 1 | 1,00 |
| Fluencia del miembro | D2(a) | Fy·Ag | 0,90 |
| Rotura del miembro | D2(b) | Fu·An·U | 0,75 |
| Bloque de corte | J4.3 | mín(0,6Fu·Anv; 0,6Fy·Agv) + Ubs·Fu·Ant, con Ubs = 1 | 0,75 |
| Whitmore, fluencia y rotura | J4.1 | Fy·Lw·t y Fu·Lwn·t | 0,90 y 0,75 |

- El grupo de pernos suma, perno a perno, el menor valor entre corte, aplastamiento y desgarro (J3.7 y J3.11).
- El perno de borde del miembro está en el extremo opuesto al perno de borde de la cartela.
- Área neta (B4.3b): cada agujero descuenta dh + 2 mm (1/16" en pernos en pulgadas); cada tramo diagonal suma s²/4g.
- Ángulo apernado por ambas alas: el gramil que cruza el talón es ga + gb − t. El script solo admite pernos en un ala.
- U en ángulos (tabla D3.1): el mayor entre 1 − x̄/l, el caso 8 (0,80 con 4 o más pernos por línea; 0,60 con 3) y la relación entre área conectada y área bruta (D3).
- Bloques que contienen solo una parte de los pernos: se comparan con esa fracción de Pu, suponiendo reparto igual.
- Whitmore: 30° a cada lado desde la primera fila hasta la última, cortado en el borde de la cartela.

## Comprobación contra ejemplos publicados

*AISC Design Examples* v14.1: D.6 (doble ángulo: φ fluencia 243 kips, U = 0,944, φ rotura 272 kips), D.9 (plancha con pernos alternados: ancho neto 11,5 in) y II.C-2 (bloque de corte del ángulo 466 kips; aplastamiento de la cartela 393 kips). Están en `scripts/test_conexion.py`.
