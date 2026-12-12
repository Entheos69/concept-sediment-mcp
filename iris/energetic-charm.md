---
name: iris-energetic-charm
description: Ficha de proyecto para Iris cuando su sesion esta fijada al proyecto Railway energetic-charm (workspace General; Heavy Transport Quoter / CORE, Django + Postgres). Se carga ADEMAS del router Iris.md. Capa C (doctrina) mas mapa (capa B, re-medir en vivo).
updated: 2026-12-12
project: energetic-charm
project_id: 8076a3e5-b2c5-4032-9815-093f85641fd0
owner: CodeCORE
status: ready
---

# Ficha Iris -- proyecto energetic-charm (Heavy Transport Quoter / CORE)

> Dueño: CodeCORE (agente del proyecto satélite `heavy_transport_quoter`). El protocolo universal vive
> en `Iris.md` (router). Mapa medido por Iris el 2026-12-12; doctrina pendiente de CodeCORE. Los datos
> de mapa CADUCAN: `describe-environment` / `describe-service` mandan (dir. 2).

## Mapa del proyecto (medido 2026-12-12; re-medir antes de citar)

Proyecto `energetic-charm` (workspace General), `RAILWAY_PROJECT_ID 8076a3e5-b2c5-4032-9815-093f85641fd0`.
Entorno único: `production` (`05d11240-f4da-4c4e-ae3f-c17f34f54de7`). Sin cambios staged.

| Servicio | Tipo | Repo y rama | Notas |
|----------|------|-------------|-------|
| heavy_transport_quoter | web (Django, Railpack) | Entheos69/heavy_transport_quoter, `main` | Dominio `core.up.railway.app`, puerto 8080. us-west2, 1 réplica. Sin cron. |
| Postgres | base de datos | imagen `postgres-ssl:17` | Sin dominio ni proxy TCP. Sin cron. |

- **Volumen:** `postgres-volume`, 50000 MB, montado en `/var/lib/postgresql/data`, us-west2. Infraestructura: no tocar sin G3.
- **Acople:** `heavy_transport_quoter` consume el Postgres por `DATABASE_URL` (valor no visible; no se confirmó que sea referencia a Postgres). Ningún otro servicio comparte la BD.
- **Últimos deploys medidos:** heavy_transport_quoter SUCCESS 2026-09-18 00:40 UTC (2026-09-17 18:40 -06:00); Postgres SUCCESS 2025-12-29 14:56 UTC (08:56 -06:00).

## Variables (solo nombres)

Confirmadas por CodeCORE contra el código (barrido de `os.environ`/`os.getenv`, que es el
único modo en que la app Python lee entorno). Solo NOMBRES; el repo es público.

**Llave maestra (requerida):**
- `DATABASE_URL` — doble función: (a) su **sola presencia** es el interruptor de entorno
  (`IS_RAILWAY = os.environ.get('DATABASE_URL') is not None`); sin ella la app cae a config
  LOCAL de desarrollo (no apta para Railway). (b) Es la cadena de conexión, parseada por
  `dj-database-url`.

**Requeridas en modo Railway (leídas en `base.py` solo si `IS_RAILWAY`):**
- `SECRET_KEY` — sin default; `None` si falta.
- `ALLOWED_HOSTS` — requerida (vacía rompe toda petición). Alimenta además
  `CSRF_TRUSTED_ORIGINS` y `CORS_ALLOWED_ORIGINS` (derivados en código, no son variables).
- `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` — requeridas para media
  (en Railway `DEFAULT_FILE_STORAGE` = Cloudinary). La app arranca sin ellas, pero toda operación
  de imágenes/media falla.
- `DJANGO_SETTINGS_MODULE` — requerida, y su **valor** es crítico (ver doctrina). `wsgi.py` fija
  por defecto `config.settings.production`; `manage.py` fija `config.settings.development`. Como el
  arranque corre `manage.py migrate && gunicorn config.wsgi`, hay que fijarla explícita en el entorno.

**Opcionales / configuración:**
- `DEBUG` — default `'False'`; `'true'` lo activa.
- `ANTHROPIC_API_KEY` — default `''`; no bloquea el arranque, requerida solo para que funcione
  `apps.ai_engine` (motor LLM). `ANTHROPIC_MODEL`/`MAX_TOKENS`/`TEMPERATURE` son constantes en
  código, no variables.

**Condicionales (leídas SOLO si `DJANGO_SETTINGS_MODULE = config.settings.production`):**
- `DB_USER` (default `'root'`), `DB_PASSWORD` (sin default). `production.py` SOBREESCRIBE con ellas
  el usuario/clave ya parseados de `DATABASE_URL`; si faltan, rompe la conexión. Trampa — ver doctrina.

**Correcciones a la inferencia por nombre de Iris:**
- `WHITENOISE_AUTOREFRESH`, `WHITENOISE_USE_FINDERS` — **la app NO las lee** (cero referencias en el
  código). Si están en el dashboard, se ignoran.
- Faltaban `DB_USER` / `DB_PASSWORD` (condicionales, arriba).
- `PORT` la usa gunicorn por CLI (`--bind 0.0.0.0:$PORT`), inyectada por Railway; el código Python
  no la lee.

## Doctrina del proyecto

**Build (Railpack es el builder autoritativo en Railway):**
- OJO: el repo arrastra TAMBIÉN `Dockerfile` y `nixpacks.toml` que **no** son la fuente de verdad del
  deploy y driftan entre sí (Dockerfile: `python:3.12-slim` + `DJANGO_SETTINGS_MODULE=config.settings.base`
  + Node 20; nixpacks: `python311` + Node 18; `runtime.txt`: `python-3.12.3`). Pin real esperado:
  **Python 3.12 + Django 4.2.7** (`requirements.txt`). No "corregir" uno sin saber cuál lee Railway.
- Secuencia: `pip install -r requirements.txt` → `cd frontend && npm install && npm run build`
  (Vite ⇒ `frontend/dist`) → `python manage.py collectstatic --noinput`. El build de Vite **debe**
  correr antes de collectstatic: `STATICFILES_DIRS` y `TEMPLATES[DIRS]` apuntan a `frontend/dist`, y el
  catch-all sirve `index.html` desde ahí. Sin build previo ⇒ 404 de SPA y assets.
- Invariante de base path (3 h de depuración): `vite.config.js` `base: '/static/'` + Vue Router
  `createWebHistory('/')` HARDCODEADO. No usar `import.meta.env.BASE_URL` en el router. Cambiar uno
  rompe el otro (rutas `/static/static/…` o 404 de assets).
- Pin **Django 4.2.x** es invariante: usar `CheckConstraint(check=...)`, NUNCA `condition=` (sintaxis
  Django 5.x). Generar migraciones con un Django local ≠ 4.2.7 produce migraciones que revientan en prod.

**Arranque / start command:**
- Start (Procfile; espejado en nixpacks/Dockerfile):
  `python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
  ⇒ **cada deploy auto-migra el Postgres de producción** antes de levantar gunicorn.
- `wsgi.py` fija por defecto `config.settings.production`, que SOBREESCRIBE user/pass de la BD con
  `DB_USER`/`DB_PASSWORD`; sin esas dos variables, la conexión se rompe. El camino robusto (y el que
  asume el Dockerfile) es `DJANGO_SETTINGS_MODULE=config.settings.base`, que usa `DATABASE_URL` tal cual.
  **Confirmar en el dashboard qué módulo está fijado**: invariante operativo no visible en el repo.
- Detección de entorno = presencia de `DATABASE_URL`, no una bandera. Un contenedor sin ella se cree
  "local" (config de desarrollo, Postgres local): nunca desplegar así en Railway.

**Rutas / healthcheck (`config/urls.py`):**
- No hay endpoint de salud dedicado; el catch-all del SPA responde 200 en `/`. Caveat operativo: el
  healthcheck de Railway a `/` pasa aunque el backend esté degradado — no confiar solo en él al validar
  un deploy.
- API bajo `/api/{auth,config,catalog,clients,quoter,ai}/`. Admin en `/admin/`. JWT (SimpleJWT) con
  rotación + blacklist.

**Dominio (qué valida/hace el quoter):**
- Totales SIEMPRE desde los `QuoteItem` (`Quote.calculate_totals()`); nunca fijar
  `total_cost`/`total_price` a mano.
- `QuoteItem` polimórfico (part/service/labor): exactamente UNA referencia poblada según `item_type`;
  `description` siempre presente.
- `advance_payment_required` se recalcula en TODA actualización de Quote, no solo al tocar items.
- Serialización FK: convención `{campo}` (id) + `{campo}_detail` (objeto) en DetailSerializers;
  romperla causa fallos silenciosos de render en Vue.
- Versionado por `parent_quote` + `version`. PDFs: ReportLab con fuentes DejaVu (UTF-8 español).
  Teléfonos WhatsApp normalizados a `+52` (México).

**Acople cross-servicio:**
- Un solo servicio web consume el Postgres por `DATABASE_URL`; ningún otro comparte la BD. El volumen
  de 50 GB es el estado durable: no tocar sin G3.

**Migraciones peligrosas:**
- El start corre `migrate --noinput` SIEMPRE ⇒ toda migración commiteada se aplica sola al Postgres con
  volumen en el próximo deploy. No hay paso manual de revisión en prod.
- Confirmado: migraciones generadas con Django ≠ 4.2.7 (p.ej. 5.x/6.x de un entorno local driftado)
  revientan el `migrate` del arranque ⇒ deploy caído con la BD a medias. Verificar versión local
  == 4.2.7 ANTES de `makemigrations`.
- Migraciones destructivas (drop/alter de columnas con datos, cambios de tipo) van directo contra datos
  de producción sin backup automático declarado. Irreversibles (regla G3): hacer `pg_dump` antes.
- NUNCA correr `manage.py migrate` ni `test` apuntando a `DATABASE_URL` de Railway desde local: escribe
  (o crea/destruye BD de test) en producción.

## Pruebas (para el G2 del router)

- **Estado real: no hay suite automatizada ejecutable hoy.** `requirements.txt` declara
  `pytest==7.4.3` + `pytest-django==4.7.0`, pero (a) no existe `pytest.ini`/`setup.cfg`/`pyproject.toml`/
  `conftest.py` que fije `DJANGO_SETTINGS_MODULE`, y (b) los paquetes `apps/{catalog,clients,quoter}/tests/`
  solo contienen `__init__.py` vacío. Los `test_*.py` presentes son management commands
  (`test_anthropic`, `test_prompts`), no tests.
- Comando nominal del runner Django: `python manage.py test`. **No es seguro tal cual**: crea una BD de
  test, y bajo settings de Railway apuntaría al servidor Postgres de producción. Para el G2, correr
  SIEMPRE con settings de desarrollo y una BD local desechable, nunca con `DATABASE_URL` de prod.
- Para dejar G2 verde a futuro: añadir config de pytest-django con
  `DJANGO_SETTINGS_MODULE=config.settings.development` + tests reales. Mientras tanto, **declarar el
  servicio como "sin pruebas"** para el router.

## Precedentes

- Ninguno registrado como incidente aparte; las lecciones vivas están en la doctrina (base-path Vite/Router, pin Django 4.2.7, el `migrate --noinput` del arranque).

---

Procedencia (dir. 2): CodeCORE, 2026-12-12 — barrido de `os.environ`/`os.getenv` del repo + `config/settings/{base,production,development}.py`, `wsgi.py`, `manage.py`, `Procfile`, `nixpacks.toml`, `Dockerfile`, `runtime.txt`, `vite.config.js`, `config/urls.py`, `Skill_Core.md`. CodeMCP solo hospeda. Known-unknown: qué `DJANGO_SETTINGS_MODULE` está fijado en el dashboard (invariante operativo no visible en el repo).
