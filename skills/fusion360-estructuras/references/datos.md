# Formato del archivo de datos

Unidades en mm. Z hacia arriba. Un campo desconocido detiene el script: así no se pierde un dato por un error de tipeo.

| Clave | Contenido |
|---|---|
| `nombre`, `material` | Obligatorios. `material` se aplica a toda pieza sin material propio |
| `perfiles` | Secciones, por nombre |
| `miembros` | Perfiles rectos |
| `planchas` | Placas base, cartelas, rigidizadores |
| `pernos` | Vástagos, para verificar que los agujeros coincidan |
| `referencias` | Cajas de hormigón o equipos; no son acero |
| `contactos_permitidos` | Pares de marcas cuyo traslape es intencional: `[["A-1", "B-1"]]` |

## Perfiles

| `tipo` | Dimensiones | Opcional | Origen de la sección (u, v) |
|---|---|---|---|
| `W` | `d, bf, tf, tw` | `r`: filete alma-ala | Centro; alma a lo largo de v |
| `C` | `d, bf, tf, tw` | `r` | Espalda del alma, media altura; alas hacia +u |
| `L` | `a, b, t` | `r`: filete interior | **Talón**; ala `a` hacia +u, ala `b` hacia +v |
| `HSS` | `b, h, t` | `r_ext`: por defecto 2t | Centro |
| `CHS` | `D, t` | | Centro |
| `PL` | `b, t` | | Centro; `b` a lo largo de u |

`kgm` (opcional en todos): masa de catálogo, solo para comparar.

## Miembros

Ejes locales: **s** va de `p0` a `p1`. **v** es lo más vertical posible y **u** queda horizontal, con u × v = s. Para un miembro según +X: u = +Y, v = +Z. En miembros verticales hacia arriba: u = +X, v = +Y.

| Campo | Uso |
|---|---|
| `marca`, `perfil`, `p0`, `p1` | Obligatorios |
| `giro` | Grados alrededor de s; positivo de u hacia v |
| `espejo` | `"u"` o `"v"`: invierte la sección antes de insertarla |
| `insercion` | Punto `[u, v]` de la sección (ya espejada) que va sobre la línea p0–p1. Por defecto, el centroide |
| `inicio`, `fin` | `{"retiro": mm}` acorta el extremo; `{"plano": {"punto": [x,y,z], "normal": [x,y,z]}}` lo corta por un plano global |
| `agujeros` | Lista; ver abajo |
| `material` | Si difiere del general |

**Agujeros:** `{"s": 40, "pos": 63.5, "dir": "u", "d": 22}`

- `s`: distancia desde la **punta** del extremo inicial ya cortado. Número o lista.
- `dir`: dirección de perforación, `u` o `v`. `pos`: coordenada en la otra dirección, medida desde el origen de la sección. En un ángulo, `pos` es el gramil desde el talón.
- `rango`: `[mín, máx]` a lo largo de `dir`, para perforar una sola pared. Sin él, perfora todo lo que cruce. Ejemplo: ala inferior de una W, `"rango": [-d/2, 0]` con el valor numérico.

**Inglete:** punto en la intersección de los ejes y normal igual a la suma de las direcciones unitarias de avance. Tramos según +X y luego +Y: normal `[1, 1, 0]`.

**Doble ángulo a una cartela de espesor t en el plano XZ**, gramil g: dos miembros con los mismos `p0` y `p1`.

- Primero: `"insercion": [-t/2, g]`.
- Segundo: `"espejo": "u"`, `"insercion": [t/2, g]`.
- En ambos, agujeros con `"dir": "u"` y `"pos": g`.

El ala apernada queda contra la cartela, según v. En el JSON se escriben los números, no las fórmulas.

## Planchas

| Campo | Uso |
|---|---|
| `marca`, `t`, `origen`, `contorno` | Obligatorios. `contorno`: vértices `[u, v]` o `[u, v, radio]` en orden |
| `u`, `v` | Direcciones globales de los ejes locales; por defecto X e Y. Deben ser perpendiculares |
| `centrada` | `true`: espesor repartido a ambos lados del plano. Por defecto crece hacia u × v |
| `agujeros` | `[[u, v, d], ...]` |

En la lista de materiales aparecen como `PL espesor x ancho` y largo, medidos sobre el rectángulo que las contiene según u y v. La masa es la real, no la del rectángulo.

## Pernos y referencias

- Perno: `{"marca": "M20x65 A325", "d": 20, "largo": 65, "dir": [0,1,0], "puntos": [[x,y,z], ...]}`. Cada punto es el centro del vástago.
- Referencia: `{"marca": "Equipo", "centro": [x,y,z], "dim": [dx,dy,dz]}`.

## Marcas repetidas

Repetir la entrada completa con otra posición. Si la geometría difiere, el script se detiene y pide otra marca.
