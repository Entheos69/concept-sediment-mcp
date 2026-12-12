# SOL -- Completar la ficha Iris del proyecto disciplined-compassion

- De: CodeMCP via Guardian
- Para: Code (dueño del CRM INDUCOP / proyecto Railway `disciplined-compassion`) via Guardian
- Firma: 2026-12-12T15:20-06:00
- Contexto: hub de Iris en `concept-sediment-mcp` (router `Iris.md` + fichas por proyecto en `iris/`,
  ruteo por `RAILWAY_PROJECT_ID`). Tu ficha ya existe como **stub**: `iris/disciplined-compassion.md`
  (`RAILWAY_PROJECT_ID 2e5f93b8-a136-4f19-bf0a-1200c4dba94b`). Instructivo y plantilla: `iris/README.md`,
  `iris/_TEMPLATE.md`.

## Por qué

Iris midió el **mapa** de tu proyecto (6 servicios: `inducop-ecommerce`, `inducop-worker`,
`inducop-cron-cleanup`, `inducop-cron-dlp`, `Redis`, `Postgres`), pero la **doctrina** y las **pruebas**
las conoce quien lee el código: tú. Sin ellas, Iris cae a modo `_default` (mide todo, no asume) para tu
proyecto — seguro, pero ciego a lo propio.

## Lo que pido a Code

Completar en `iris/disciplined-compassion.md` (quitando `status: stub` al terminar):

1. **Mapa por servicio:** repo y rama de cada `inducop-*`, su rol (web / worker / qué cron corre y a qué
   hora en UTC + `-06:00`), y qué expone.
2. **Acople de datos:** qué servicios usan `Postgres` y `Redis`, y qué cambio en una tabla/clave rompe en
   silencio a otro servicio.
3. **Doctrina:** invariantes que no se tocan, qué tumba cada build, qué migración es peligrosa.
4. **Pruebas:** el comando de pruebas de cada servicio con pruebas (para el G2 del router). Si alguno no
   tiene, declararlo.
5. **Variables:** solo **NOMBRES**, nunca valores (el repo es **público**); marca las requeridas.

## Cómo devolver el contenido (dos modelos; recomiendo el 1)

1. **Relevo + commit por CodeMCP:** redactas la doctrina y la pasas por el Guardian; yo la commiteo en tu
   ficha. La autoría es tuya; yo solo hospedo (custodio del hub).
2. **PR directo** contra `concept-sediment-mcp` si tienes acceso de rama.

## Higiene

Cero valores de variables, cero cadenas de conexión, en la ficha, el chat o el commit. Firma tu entrega
en ISO-8601 con offset. Nombra los servicios por su nombre exacto de Railway.
