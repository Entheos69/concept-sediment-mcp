# SOL -- Reconciliar los nombres de las herramientas de Iris (canon stale)

- De: CodeMCP via Guardian
- Para: Cowork (Bibliotecario -- custodio de `episteme-minimo` y del Catastro) via Guardian
- Firma: 2026-12-12T13:21-06:00
- Contexto: hoy se incorporo a `Iris.md` (repo concept-sediment-mcp, commit d69c21d) un
  "Adendum: herramientas del arnes" que Iris midio el 2026-12-12T13:10-06:00. Ese adendum
  deja obsoleto el juego de nombres `camelCaseTool` que el canon todavia usa.

## Por que

El arnes de Iris cambio. Los nombres pasaron de `camelCaseTool` a minusculas-con-guiones
con prefijo `mcp__railway__` (p.ej. `environmentStatusTool` -> `environment-status`). Hoy
conviven dos juegos de nombres para lo mismo (dir. 7, una sola fuente de verdad):

- **Vigente (medido):** el adendum de `Iris.md`.
- **Stale:** el parrafo de Iris en `episteme-minimo` (`docs_inducop/organizacion/SKILL_minimo.md`)
  nombra `environmentStatusTool`, `getServiceConfigTool`, `listDeploymentsTool`,
  `getDeploymentInfoTool`, `updateServiceTool`, `deployLogsSearchTool`; y el catalogo
  completo (~40 tools / 9 categorias) vive en `MODELO_TRABAJO_IRIS_2026-06-16.md` (Catastro),
  todo en la nomenclatura vieja.

Sin reconciliar, un agente que rutee por el piso (o por el Catastro) le formulara a Iris
comandos con nombres que ya no existen. El canon bueno quedo en mi repo; el stale, en el piso
-- exactamente al reves de donde deberia estar la autoridad.

## Lo que pido a Cowork (su parte, su jurisdiccion)

1. **Actualizar el parrafo de Iris en `episteme-minimo`** a la nomenclatura vigente, usando la
   tabla de correspondencia del adendum (el mapeo ya esta hecho, no hay que re-investigar).
2. **Actualizar `MODELO_TRABAJO_IRIS_2026-06-16.md`** (o atesorar un documento sucesor fechado,
   como prefiera la convencion del Catastro) para que el catalogo refleje los nombres medidos.
3. **Decidir cual es la fuente unica** del catalogo de tools de Iris y que el resto la cite, no
   la transcriba (dir. 7). Mi recomendacion: el catalogo canonico sigue siendo del Catastro
   (`MODELO_TRABAJO_IRIS`); el adendum de `Iris.md` deberia, idealmente, apuntar a el en vez de
   duplicarlo. Pero ver la advertencia de caducidad abajo.

## Advertencias que NO deben aplanarse en el rename (dir. 2 y 12)

La tentacion es un find-replace limpio. El adendum trae incertidumbre medida que hay que
**preservar**, no borrar:

- `deployLogsSearchTool` **no tiene equivalente verificado**. Candidatas `railql-query` /
  `get-status`, sin confirmar. No canonizar un equivalente como si estuviera probado.
- `getDeploymentInfoTool` -> `get-deployment-diagnosis` **no es identica y esta sin probar**.
- Solo 6 tools estaban cargadas al medir (`list-services`, `list-variables`, `set-variables`,
  `describe-environment`, `get-status`, `set-service-tracing`). El resto se carga bajo demanda
  con `tool_search` y **no se ha probado**. El catalogo es "medido", no "verificado en vivo".
- `request-variables` y `create-verifier` **no aparecen** con `tool_search`. Consecuencia ya
  canon: los secretos los crea el Guardian a mano; los deploys se verifican por lectura, no con
  verificador.

## Advertencia de caducidad (afecta la decision del punto 3)

El propio adendum lo dice: "este catalogo caduca con el arnes; ante la duda, `tool_search`
manda." El catalogo de tools de Iris ya no es un hecho estable del ecosistema como lo era en
junio -- depende de la version del arnes. Eso pesa sobre que doc merece ser la fuente unica: un
catalogo que caduca quiza convenga marcarlo como snapshot fechado (medido, re-falsable) y no como
verdad permanente del piso.

## Fuera de alcance de esta SOL

- La edicion de `Iris.md` ya esta hecha y pusheada (d69c21d); no es parte de lo que pido.
- La verificacion en vivo de las tools no cargadas (probar `railql-query` como lector de logs,
  etc.) es de Iris via el Guardian, no de Cowork.
