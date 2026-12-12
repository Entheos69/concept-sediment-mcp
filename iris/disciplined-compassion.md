---
name: iris-disciplined-compassion
description: Ficha de proyecto para Iris cuando su sesion esta fijada al proyecto Railway disciplined-compassion (CRM INDUCOP y auxiliares). Capa C (doctrina durable) mas pistas de mapa (capa B, re-medir en vivo). La escribe Code (agente dueno del proyecto); CodeMCP solo hospeda.
updated: 2026-12-12
project: disciplined-compassion
project_id: 2e5f93b8-a136-4f19-bf0a-1200c4dba94b
owner: Code
status: ready
---

# Ficha Iris -- proyecto disciplined-compassion

> Dueño: Code. El protocolo universal vive en `Iris.md` (router); esta ficha es SOLO lo propio de
> este proyecto. Los datos de mapa CADUCAN: `describe-environment` / `describe-service` mandan; esto es
> pista, no verdad que se cite sin re-medir (dir. 2). Lo que es ajuste de Railway (rama fuente,
> start-command override, horario del cron, dominio, healthcheck) se re-mide en vivo; lo que deriva del
> codigo (comandos, acoples, invariantes, pruebas) va afirmado.

## Mapa del proyecto (medido por Iris 2026-12-12T14:41-06:00; re-medir antes de citar)

Proyecto `disciplined-compassion`, entorno `production`. **Los 4 servicios `inducop-*` comparten la MISMA
imagen/repo**: un solo codebase Django. Lo que los distingue es el **start-command override** de Railway
(solo el web corre `start.sh`).

Repo de los 4: `github.com/Entheos69/inducop-ecommerce`, rama `main` (rama fuente por servicio = ajuste
de Railway; re-medir con `describe-service`).

| Servicio | Tipo | Arranque (override Railway) | Expone |
|----------|------|-----------------------------|--------|
| `inducop-ecommerce` | web | `./start.sh` → `collectstatic` + `migrate` + `gunicorn industrial_ecommerce.wsgi` (2 workers, 4 threads, gthread, bind `0.0.0.0:$PORT`) | HTTP público (sitio CRM v3.0) sobre el dominio Railway/custom |
| `inducop-worker` | worker | `celery -A industrial_ecommerce worker -l info --concurrency=2 --time-limit=120` (celery PURO, **no** `start.sh`: el worker NO migra ni hace collectstatic — F8) | nada |
| `inducop-cron-cleanup` | cron | `python manage.py cleanup_errors` (retención `ErrorLog`, M10). Horario documentado `0 9 * * *` (= 03:00 `-06:00`) — **horario y flags = ajuste de Railway, re-medir** | nada |
| `inducop-cron-dlp` | cron | `python manage.py dlp_alert` (DLP N1). Corre **cada hora** (`0 * * * *`), alineado a la ventana de 60 min — **re-medir horario en Railway** | nada |
| `Postgres` | base de datos | servicio gestionado Railway | conexión interna |
| `Redis` | cache / broker | servicio gestionado Railway | conexión interna |

## Doctrina del proyecto

**Acople de datos — quién comparte qué (y qué rompe en silencio):**

- **Postgres** lo comparten los 4 `inducop-*` (misma BD). Guardarraíles operativos: solo el **web** migra
  (worker y crons no) — tras un deploy con migración, confirmar que `inducop-ecommerce` reinició y aplicó
  la migración ANTES de confiar en worker/crons. Una migración destructiva (G3) golpea a los 4 a la vez y
  es irreversible en el Postgres de Railway.
- **Redis** = broker de Celery (db=0) + cache cross-worker (db=1), aislados por db (invariante: no
  colapsarlas). Guardarraíl operativo clave: **no apagar ni escalar a 0 `inducop-worker` mientras
  `SEND_ASYNC=True`** (los emails se encolan y dependen del worker; reversible con `SEND_ASYNC=False`).
  `REDIS_URL` la inyecta el servicio Redis y es requerida en prod.

**Invariantes que no se tocan:**

- Imagen `python:3.13-slim` (Dockerfile) — paridad con el venv local 3.13.7. **No** subir a 3.14.
- Prod instala **`requirements-prod.txt`** (lock generado por uv, con hashes). **Nunca** editar a mano los
  `.txt`; se edita el `.in` y se recompila con uv (un dep flotante tumbó el servicio en S204). uv NO entra
  al build de prod (solo herramienta local); Railway sigue con `pip install -r requirements-prod.txt`.
- `collectstatic` + `migrate` corren en **runtime** (`start.sh`, solo web), NO en el Dockerfile (las env
  vars no existen en build-time).
- Orden en `INSTALLED_APPS`: `staticfiles` ANTES de `cloudinary_storage`.
- Centinela de entorno = **`RAILWAY_ENVIRONMENT`** (NO `DATABASE_URL`: la DB local también es Postgres y
  también trae `DATABASE_URL`).
- `USE_TZ = IS_RAILWAY` → **prod corre en UTC** (SSOT `core/tiempo.py`; relevo de jornada 5am).
- Extensiones en minúsculas (Railway es case-sensitive).
- DLP N1: `DLP_N1_ENABLED` es SSOT en `inducop-ecommerce`; el cron `inducop-cron-dlp` la consume por
  **variable-referencia** (`${{...}}`, resuelve en vivo → sin drift). No duplicar el valor.

**Qué tumba cada build:** un dep sin pin que flota en un rebuild (S204); editar los `requirements*.txt`
a mano (un hook los bloquea); romper la paridad de Python; un import con emoji en `print`/`logger`
(encoding Windows, aplica al desarrollo local). **Migración peligrosa:** cualquier DDL contra el Postgres
de Railway (G3) — listar modelos/campos afectados y presentar al Guardián antes de correr; los crons/worker
NO migran, solo el web.

**Healthcheck / rutas:** healthcheck y dominio público = ajuste de Railway (re-medir con `describe-service`).
El landing público del web es el catálogo (`/productos/catalogo/`). worker y crons no exponen puerto.

**Variables (solo NOMBRES; valores jamás — repo público).** El inventario completo del **servicio web**
(68 nombres + veredictos) vive en el repo privado `docs/estado/VARIABLES_RAILWAY.yaml` y se carea con
`python manage.py flags_usuario --careo`. El valor real de una env var SOLO es observable dentro del
proceso. `inducop-worker` y los crons tienen su propio inventario (no cubierto por ese YAML).

- **Requeridas (infra, prod):** `DATABASE_URL`, `SECRET_KEY`, `ALLOWED_HOSTS`, `REDIS_URL`,
  `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`,
  `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_PORT`, `EMAIL_USE_TLS`,
  `ANTHROPIC_API_KEY`. (`RAILWAY_ENVIRONMENT` la inyecta Railway = centinela de entorno.)
- **Toggles de operación (no requeridas, cambian comportamiento):** `SEND_ASYNC` (hace al worker
  load-bearing), `DLP_N1_ENABLED`, `DLP_N1_THRESHOLD`, `DLP_N1_VOLUME_THRESHOLD`, `DLP_N1_WINDOW_MINUTES`,
  `CELERY_WORKER_CONCURRENCY`, `CELERY_WORKER_MAX_TASKS_PER_CHILD`, `DEBUG`.
- **Familia de feature-flags** (`ALEX_*`, `AUTHZ_*`, `AXES_ENABLED`, `PERFIL_VISTAS_NAV_ENABLED`, modelos
  de IA `AI_MODEL_*`, correos `CONTACT_EMAIL_RECIPIENT`/`MANAGER_EMAIL`/`DEFAULT_FROM_EMAIL`/…): ver el YAML
  careable. No se citan valores aquí.

## Pruebas (para el G2 del router)

**Un solo codebase → una sola suite para los 4 servicios `inducop-*`** (no hay suites por servicio).

- Comando: `pytest` (config en `pytest.ini`: `DJANGO_SETTINGS_MODULE=industrial_ecommerce.settings`,
  `addopts = --create-db --nomigrations`). Variante rápida por módulo (gate G2 de push):
  `pytest <modulo> --nomigrations -x --timeout=30`.
- **NO usar `python manage.py test` ni `migrate`/`makemigrations` como "prueba":** en este proyecto la DB
  remota de Railway está siempre viva y esos comandos escriben a producción. `pytest --create-db` crea una
  DB de prueba aparte.
- Rojos esperados = **entorno**, no deuda: Cloudinary es solo-prod; regresiones se leen por **diff de IDs**,
  nunca por conteo.
- `Postgres` y `Redis` (servicios gestionados) no tienen suite propia.

## Playbook de intervención (Mirador)

No hay un playbook Mirador dedicado para este proyecto. Runbooks operativos vigentes (repo privado,
pointers para el Guardián/Code): `docs/MANUAL_OPERACIONES_CORE.md` (retención/crons),
`docs/vuelo/RUNBOOK_ROTACION_SECRETOS_RAILWAY_2026-10-28.md` (rotación de secretos).

## Precedentes (incidentes con lección)

- **2026-08 (S204) — dep flotante tumbó el servicio.** `anthropic` sin techo arrastró `httpx`/brotli en un
  rebuild y tiró a Alex en prod. Arreglo: lockfile universal uv con hashes (`requirements-prod.txt`);
  pip-audit CI (ratchet, S207). *Para Iris:* un build/boot que falla tras deploy sin cambio de código →
  sospechar dep flotante; el fix es el lock, **no** un revert.
- **(S151) — `SEND_ASYNC=True` invisible ~6 meses.** El worker era load-bearing y nadie lo miraba. *Para
  Iris:* no escalar `inducop-worker` a 0 ni apagarlo mientras `SEND_ASYNC=True` → pérdida silenciosa de
  emails encolados.
- **(S158) — flag fantasma.** Una var que el código leía y el servicio no definía costó 6 sesiones. *Para
  Iris:* el valor de una env var solo se observa dentro del proceso; el inventario (`VARIABLES_RAILWAY.yaml`)
  es la foto, el careo (`flags_usuario --careo`) es el testigo.
- **2026-10 (S228) — incidente de seguridad (detalle en runbook privado).** *Para Iris:* al tocar
  config o secretos de este proyecto, tratarlos con cuidado y confirmar con el Guardián antes de nada;
  el estado y la bitácora de rotación viven en `docs/vuelo/RUNBOOK_ROTACION_SECRETOS_RAILWAY_*` (repo
  privado), no en esta ficha pública.
- **Webhook GitHub→Railway flakea a veces.** Verificar con `listDeploymentsTool` que el commit esperado
  quedó desplegado ANTES de probar un cambio.

---

Entrega firmada: 2026-12-12T15:28-06:00 · Code (dueño de disciplined-compassion).

Lo que Code marcó como re-medir con Iris (no afirmable desde código): rama fuente de cada servicio, el override exacto del start-command en Railway, el horario real de ambos crons, el dominio público y el healthcheck. El resto (comandos, acoples, invariantes, pruebas, precedentes) sí deriva del código y docs.
