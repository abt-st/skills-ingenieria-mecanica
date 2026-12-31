# Skills de ingeniería mecánica

Skills para Claude Code: modelado en Fusion 360 de piezas mecanizadas y estructuras de acero, inserción de piezas de catálogo, cálculo de elementos de máquinas, elementos finitos, conexiones apernadas, memorias de cálculo, tolerancias, fabricabilidad y revisión de planos.

## Instalación

En Claude Code, como dos mensajes separados:

```
/plugin marketplace add abt-st/skills-ingenieria-mecanica
```

```
/plugin install ingenieria-mecanica@ingenieria-mecanica
```

Con Node.js, para otros agentes compatibles:

```bash
npx skills add abt-st/skills-ingenieria-mecanica
```

## Skills

| Skill | Uso | Origen |
|---|---|---|
| `fusion360-mecanizado` | Modelar en Fusion 360 piezas para fresado, torneado y taladrado | Adaptación propia, en español |
| `fusion360-estructuras` | Modelar estructuras de acero en Fusion 360 desde un archivo de datos: marcas, lista de materiales, masa e interferencias | Propia, en español |
| `3dfindit-fusion` | Buscar piezas de catálogo en 3Dfindit e insertar su STEP en Fusion 360; la descarga la hace el usuario | Propia, en español |
| `conexiones-apernadas` | Gramiles y verificación de conexiones apernadas en tracción (AISC 360-22 LRFD) | Propia, en español |
| `machine-element-sizing` | Pernos, ejes, rodamientos, resortes, soldaduras y engranajes | BaratiLab, con correcciones |
| `quick-fea` | Elementos finitos de una pieza STEP: tensiones, deformación y frecuencias naturales | BaratiLab, con correcciones |
| `engineering-calc-report` | Memorias de cálculo con fuentes, supuestos y control de unidades | BaratiLab, con correcciones |
| `tolerance-stackup` | Cadenas de tolerancias: peor caso, RSS y Monte Carlo | BaratiLab, con correcciones |
| `dfm-review` | Fabricabilidad de una pieza | BaratiLab |
| `drawing-gdt-review` | Revisión de planos y GD&T | BaratiLab, con correcciones |

## Requisitos

- Python 3. `tolerance-stackup` necesita `numpy` y `matplotlib`: `pip install numpy matplotlib`.
- Para `quick-fea`: `pip install gmsh scikit-fem matplotlib`. Para `engineering-calc-report`: `pip install pint`.
- Para `fusion360-mecanizado`, `fusion360-estructuras` y `3dfindit-fusion`: Fusion 360 abierto, con *Preferencias → General → API → Fusion MCP Server* activado y el conector configurado en Claude Code.
- Para `3dfindit-fusion`: cuenta gratuita en [3Dfindit](https://www.3dfindit.com/en/). La skill no automatiza búsquedas ni descargas en el sitio, porque sus [términos de uso](https://www.cadenas.com/terms-of-use/) lo prohíben.

## Ejemplos

- «Diseña en Fusion un soporte mecanizado en acero para un rodamiento 6205».
- «Modela en Fusion un marco arriostrado de 3,2 x 3 m con columnas HSS y viga W200, y dame la lista de materiales».
- «Agrega a Fusion un rodamiento lineal SC12UU de catálogo».
- «Dimensiona cuatro pernos 8.8 para una carga de tracción de 24 kN».
- «Verifica la conexión de una diagonal 2L4x4x3/8 con tres pernos M20 a una cartela de 12 mm, Pu = 300 kN».
- «Calcula la tensión y la deformación de este soporte.step con 500 N en el extremo».
- «Prepara la memoria de cálculo de esta conexión».
- «Revisa si esta pieza se puede fabricar en una fresadora de 3 ejes».

## Límites

Los valores son orientativos. Los resultados no reemplazan las normas aplicables ni la revisión de un profesional competente.

- `quick-fea` analiza un solo cuerpo, en régimen elástico lineal: sin contacto, precarga de pernos ni plasticidad. Con varios cuerpos en contacto el resultado no es válido; descartarlo si `equilibrium_error_pct` supera 1 %.
- `engineering-calc-report` informa margen de seguridad y `conexiones-apernadas` trabaja en LRFD: indicar en la memoria el criterio de cada verificación.

## Créditos y licencia

MIT. Cada carpeta de `skills/` incluye los avisos de sus autores.

- [BaratiLab/mechanical-engineering-skills](https://github.com/BaratiLab/mechanical-engineering-skills): seis skills y parte de las reglas de mecanizado. `dfm-review` se incluye sin cambios; las otras cinco tienen estas correcciones:
  - `quick-fea`: el margen usa la tensión máxima convergida, no el percentil 99; `--exclude` aparta una singularidad justificada; rechaza un caso de carga incompleto.
  - `machine-element-sizing`:
    - Rodamientos: la carga axial exige `--X` y `--Y`.
    - Ejes: el factor `--n` se aplica también a la fluencia; `--d` verifica un diámetro elegido; `--Se-prime` para no ferrosos; acabado superficial según Shigley, 11.ª edición.
    - Engranajes: rechaza menos de 12 dientes.
  - `tolerance-stackup`: rechaza desviaciones negativas y distribuciones desconocidas; lee los CSV de Excel en español.
  - `engineering-calc-report`: escribe la memoria en UTF-8 también en Windows.
  - `quick-fea` y `engineering-calc-report` ya no citan skills que no están en este paquete.
  - `drawing-gdt-review`: tolerancias generales según ISO 2768:2026 e ISO 22081.
- [marullialessandro-svg/fusion360-skill-italiano](https://github.com/marullialessandro-svg/fusion360-skill-italiano) y [rahayesj/ClaudeFusion360MCP](https://github.com/rahayesj/ClaudeFusion360MCP): base de `fusion360-mecanizado`.
