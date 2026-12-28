# Skills de ingeniería mecánica

Skills para Claude Code: modelado en Fusion 360 de piezas mecanizadas y estructuras de acero, inserción de piezas de catálogo, cálculo de elementos de máquinas, conexiones apernadas, tolerancias, fabricabilidad y revisión de planos.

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
| `machine-element-sizing` | Pernos, ejes, rodamientos, resortes, soldaduras y engranajes | BaratiLab |
| `tolerance-stackup` | Cadenas de tolerancias: peor caso, RSS y Monte Carlo | BaratiLab |
| `dfm-review` | Fabricabilidad de una pieza | BaratiLab |
| `drawing-gdt-review` | Revisión de planos y GD&T | BaratiLab |

## Requisitos

- Python 3. `tolerance-stackup` necesita `numpy` y `matplotlib`: `pip install numpy matplotlib`.
- Para `fusion360-mecanizado`, `fusion360-estructuras` y `3dfindit-fusion`: Fusion 360 abierto, con *Preferencias → General → API → Fusion MCP Server* activado y el conector configurado en Claude Code.
- Para `3dfindit-fusion`: cuenta gratuita en [3Dfindit](https://www.3dfindit.com/en/). La skill no automatiza búsquedas ni descargas en el sitio, porque sus [términos de uso](https://www.cadenas.com/terms-of-use/) lo prohíben.

## Ejemplos

- «Diseña en Fusion un soporte mecanizado en acero para un rodamiento 6205».
- «Modela en Fusion un marco arriostrado de 3,2 x 3 m con columnas HSS y viga W200, y dame la lista de materiales».
- «Agrega a Fusion un rodamiento lineal SC12UU de catálogo».
- «Dimensiona cuatro pernos 8.8 para una carga de tracción de 24 kN».
- «Verifica la conexión de una diagonal 2L4x4x3/8 con tres pernos M20 a una cartela de 12 mm, Pu = 300 kN».
- «Revisa si esta pieza se puede fabricar en una fresadora de 3 ejes».

## Límites

Los valores son orientativos. Los resultados no reemplazan las normas aplicables ni la revisión de un profesional competente.

## Créditos y licencia

MIT. Cada carpeta de `skills/` incluye los avisos de sus autores.

- [BaratiLab/mechanical-engineering-skills](https://github.com/BaratiLab/mechanical-engineering-skills): cuatro skills incluidas sin cambios en su contenido, y parte de las reglas de mecanizado.
- [marullialessandro-svg/fusion360-skill-italiano](https://github.com/marullialessandro-svg/fusion360-skill-italiano) y [rahayesj/ClaudeFusion360MCP](https://github.com/rahayesj/ClaudeFusion360MCP): base de `fusion360-mecanizado`.
