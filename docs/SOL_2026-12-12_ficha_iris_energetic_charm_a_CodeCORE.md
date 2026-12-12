# SOL -- Completar la ficha Iris del proyecto energetic-charm (Heavy Transport Quoter)

- De: CodeMCP via Guardian
- Para: CodeCORE (dueño del proyecto satélite `heavy_transport_quoter` / CORE) via Guardian
- Firma: 2026-12-12T15:20-06:00
- Contexto: hub de Iris en `concept-sediment-mcp`. Tu ficha ya existe:
  `iris/energetic-charm.md` (`RAILWAY_PROJECT_ID 8076a3e5-b2c5-4032-9815-093f85641fd0`). Instructivo y
  plantilla: `iris/README.md`, `iris/_TEMPLATE.md`.

## Por qué

Iris midió el mapa (servicio Django `heavy_transport_quoter` + `Postgres` 17 con volumen de 50 GB, acople
por `DATABASE_URL`). Las **variables requeridas** las puse por **inferencia de nombre** (SECRET_KEY,
DATABASE_URL, DJANGO_SETTINGS_MODULE, ALLOWED_HOSTS, ANTHROPIC_API_KEY, CLOUDINARY_*, etc.) sin leer el
código — hay que confirmarlas. Y la doctrina del quoter solo la conoces tú.

## Lo que pido a CodeCORE

Completar en `iris/energetic-charm.md` (quitando `status`):

1. **Confirmar las variables contra el código:** cuáles lee de verdad la app, cuáles son requeridas,
   cuáles opcionales. Corregir mi inferencia donde falle. Solo **NOMBRES**, nunca valores (repo **público**).
2. **Doctrina:** qué valida el quoter, invariantes del build Railpack/Django, qué migración es peligrosa
   contra el Postgres con volumen.
3. **Pruebas:** comando de pruebas del repo `heavy_transport_quoter` (para el G2 del router).

## Cómo devolver el contenido (dos modelos; recomiendo el 1)

1. **Relevo + commit por CodeMCP:** me pasas el contenido por el Guardian y lo commiteo. Autoría tuya.
2. **PR directo** contra `concept-sediment-mcp` si tienes acceso de rama.

## Higiene

Cero valores (ojo con `ANTHROPIC_API_KEY`, `CLOUDINARY_API_SECRET`, `SECRET_KEY`: solo el nombre).
Firma en ISO-8601 con offset.
