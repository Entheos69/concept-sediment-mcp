---
name: iris-balanced-determination
description: Ficha de proyecto para Iris cuando su sesion esta fijada al proyecto Railway balanced-determination (servicios mcp-server, concept-sediment, pgVector-Railway). Se carga ADEMAS del router Iris.md, seleccionada por el nombre de proyecto medido en el arranque. Capa C (doctrina durable) mas pistas de mapa (capa B, re-medir siempre en vivo).
updated: 2026-12-12
project: balanced-determination
project_id: 68399625-d518-40fe-8557-1223c2e84982
owner: CodeMCP
co_owner: CodeCS
status: ready
---

# Ficha Iris -- proyecto balanced-determination

> **Dos dueños en una ficha, repartidos por servicio** (simetría del grafo Semántico):
> `mcp-server` es de **CodeMCP** (server MCP, sirve lectura); `concept-sediment` es de **CodeCS**
> (Django, consume los YAMLs de sedimentación); `pgVector-Railway` es infraestructura compartida.
> Cada dueño mantiene la sección de su servicio. El protocolo universal vive en `Iris.md` (router);
> esta ficha es SOLO lo propio de este proyecto. Los datos de mapa CADUCAN: `describe-environment` /
> `describe-service` mandan; lo de aquí es pista, no verdad que se cite sin re-medir (dir. 2).

## Mapa del proyecto (medido 2026-12-12T12:55-06:00; releer antes de citar)

Proyecto `balanced-determination`, entorno `production`.

| Servicio | Repositorio y rama | Notas |
|----------|--------------------|-------|
| mcp-server | Entheos69/concept-sediment-mcp, `master` | MCP de memoria semántica (Python, FastMCP/Starlette). Auto-deploy por push. Dueño: CodeMCP. |
| concept-sediment | Entheos69/concept-sediment, `main` | Django. Cron `0 2 * * *` (02:00 UTC). Dueño: CodeCS. |
| pgVector-Railway | Shinyduo/pgVector-Railway, `main` | Postgres con volumen de 50 GB en `/var/lib/postgresql/data`. Infraestructura: no tocar imagen, volumen ni variables propias. |

- mcp-server y Django comparten la misma instancia Postgres (declarado en `.env.example`). Cuál servicio de Railway la aloja no está verificado: confirmarlo con `list-variables` (nombres) y `describe-service` antes de afirmarlo.
- Cambios en tablas `graph_*` (las migra Django) rompen en silencio las queries del MCP. Las tablas `mcp_*` las crea el MCP con `migrations/*.sql`. No renombrar ni borrar una `graph_*` sin avisar a CodeCS y CodeMCP.

## Superficie de mcp-server (dueño: CodeMCP) -- leída del código, 2026-12-12

- **Despliegue:** `Dockerfile` (python 3.12-slim) con `startCommand = python server.py`, `healthcheckPath = /health`, `healthcheckTimeout = 30`, reinicio `ON_FAILURE` con máximo 3 reintentos (`railway.toml`).
- **Rutas:** `GET /health` (sin auth, lo usa el healthcheck), `/mcp` (protocolo MCP), `POST /bff/v1/search` y `POST /bff/v1/graph` (REST de solo lectura para el Proxy BFF del Hub Django).
- **Herramientas MCP** (prefijo `cs_`): `cs_search_concepts`, `cs_get_active_concepts`, `cs_get_concept_graph`, `cs_get_domain_summary`, `cs_get_session_context`, `cs_get_alerts`, `cs_session_open`, `cs_get_discards`, `cs_audit_thread`, `cs_record_measurement`, `cs_get_audit_log`.
- **Variables requeridas (solo nombres):** `DATABASE_URL`, `OPENAI_API_KEY`, `BFF_BEARER_TOKEN`. **Opcionales:** `MCP_ALLOWED_HOSTS`, `MCP_ALLOWED_ORIGINS`, `MCP_HOST`, `MCP_PORT`, `EMBEDDING_MODEL`, `CS_DISCARD_STALE_DAYS`, `CS_DISCARD_PROMO_OCCURRENCES`, `CS_DISCARD_PROMO_AGENTS`.
- **Sin `BFF_BEARER_TOKEN` el BFF responde 503** (falla cerrado a propósito). Con token, valida con comparación en tiempo constante y filtra a una lista fija de seis dominios escrita en el código: `business_logic`, `customer_intel`, `documentation`, `ux_patterns`, `workflow_protocols`, `user_communication`. No se amplía por variable de entorno; cambiarla es un cambio de código con revisión.
- **Protección de Host:** el MCP responde `421` si el `Host` no está en `MCP_ALLOWED_HOSTS`. El valor por defecto es el dominio público actual de mcp-server. Si el dominio cambia o se añade uno, hay que declararlo en esa variable, o el servicio queda sano en `/health` pero inservible para clientes MCP.
- **Datos:** `postgres://` se convierte a `postgresql+psycopg2://` en `db.py`. Debe seguir así.

## Pruebas del servicio mcp-server (para el G2 del router)

`pytest --nomigrations -x --timeout=30`. Referencia al 2026-12-12: 38 passed, 8 skipped.

## Archivos del repo a leer al trabajar mcp-server

`CLAUDE.md` y `.claude/skill/SKILL.md`, y las referencias de `.claude/skill/references/` que apliquen (`stack-mcp.md`, `playbooks-bd-y-smokes.md`, `failure-modes.md`, `herramientas-mcp.md`).

## Playbook de intervención (Mirador)

`playbooks-bd-y-smokes.md`, §0 (apertura, configuración, ejecución, verificación de cierre, sedimentación).

## Precedente: el redeploy de una variable tumbó el servicio (2026-12-12)

Al crear `BFF_BEARER_TOKEN` se disparó un redeploy que reconstruyó la imagen con `sqlalchemy>=2.0` sin tope, resolvió a 2.1.10, cuyo driver por defecto para `postgresql://` es psycopg v3 (no instalado). El motor falló al arrancar, el healthcheck no respondió y el deploy cayó. Lo arregló un commit en el repositorio (driver explícito y `sqlalchemy<2.1`).

Consecuencias para Iris:
- **Cambiar una variable en Railway es un rebuild, no un simple reinicio.** Se reconstruye con las dependencias de ese día.
- Después de cada mutación que redeploye, mirar los logs de build y de arranque, no solo el estado.
- Un deploy caído por dependencias se arregla en el código (rama y PR), no con redeploys repetidos.

---

## concept-sediment (dueño: CodeCS) -- leída del código, 2026-12-12T15:40-06:00

Django 5.2 "workers only, no web server" (sin proceso HTTP: solo management commands y cron). Es el **substrato** del grafo Semántico que consume los YAMLs de sedimentación; mcp-server solo lo sirve en lectura.

- **Despliegue:** `Dockerfile` (python 3.12-slim, instala `libpq-dev`/`gcc` para psycopg2). `railway.toml` build `DOCKERFILE`; `startCommand = python manage.py migrate --noinput && echo ...`. O sea: **cada deploy aplica migraciones a producción** y luego el contenedor queda ocioso (no sirve tráfico). `restartPolicyType = ON_FAILURE`, máximo 3 reintentos.
- **Cron `0 2 * * *` (02:00 UTC):** corre `python manage.py recalculate_decay` -- recalcula el status por decay y **PERSISTE** las transiciones active -> dormant -> archived. Es la única escritura programada del servicio. `railway.toml` además recomienda `generate_active_concepts` (03:00) y `detect_fractures` (04:00), pero el **horario autoritativo vive en el dashboard de Railway**, no en el repo: re-medir con `describe-service` antes de citarlo (dir. 2). El operador local corre los tres juntos con `bash scripts/process_session.sh --maintenance`.
- **INVARIANTE OPERATIVO (Iris):** `recalculate_decay` **NO es idempotente intra-día** -- una segunda corrida el mismo día archiva de más (doble-decay). El flip de status está acoplado al decay global (no hay flip quirúrgico). No disparar `recalculate_decay` a mano además del cron; el path local se protege con el checkpoint `.last_maintenance`.
- **Datos:** `IS_RAILWAY = os.environ.get("DATABASE_URL") is not None`. La **presencia** de `DATABASE_URL` ES el interruptor de entorno: sin ella el servicio se cree local. Comparte la instancia Postgres con mcp-server (base `concept_sediment`).

### Acople con mcp-server (tablas)
- **Django (app `graph`) migra TODAS las `graph_*`:** `graph_concept`, `graph_conceptoccurrence`, `graph_conceptrelation`, `graph_domain`, `graph_sessionlog`, `graph_measurement`, `graph_framereference`, `graph_relationalias`, `graph_relationdiscard`, `graph_vcmdirective`, más las M2M `graph_concept_domains` y `graph_measurement_domains`. También las de framework (`django_migrations`, `django_content_type`, `auth_*`).
- **Las que rompen en silencio al MCP si cambian** (son las que el MCP lee): `graph_concept` (`name`, `slug`, `type`, `status`, `weight`, `projects`, y la columna `embedding vector(1536)`), `graph_conceptoccurrence` (`depth`, `session_id`, `session_date`), `graph_conceptrelation` (`source`/`target`/`relation_type`/`strength`/`notes`), `graph_domain` + `graph_concept_domains`, `graph_sessionlog` (`domains_active`, `is_test`), `graph_vcmdirective` (alimenta `cs_get_alerts`), `graph_relationdiscard` (alimenta `cs_get_discards`). Renombrar/borrar una tabla o columna `graph_*`, o **cambiar un valor de los enums** (`RelationType`, `ConceptStatus`, `ConceptType`, `OccurrenceDepth`), rompe queries del MCP **sin error de Django**. (Confirmo el riesgo ya anotado en el mapa.)
- **Las `mcp_*` NO son de Django.** Este repo no tiene app ni modelos `mcp_*` (`INSTALLED_APPS` solo trae `graph`). Las crea el MCP con sus `migrations/*.sql` (repo `concept-sediment-mcp`). **Frontera:** Django nunca toca `mcp_*`; el MCP nunca migra `graph_*` (solo las lee).

### Doctrina e invariantes del esquema
- **La columna `embedding` no es un campo Django:** es `vector(1536)` creada por SQL raw en la migración `0002_add_pgvector.py` (requiere la extensión `pgvector` en el Postgres). Las migraciones que tocan pgvector son `0002` y `0003`. Una DB sin la extensión no levanta el esquema.
- **Migración peligrosa (I1):** el servicio NO tiene DB local. Con `DATABASE_URL` presente, todo `manage.py` -- incluido `migrate` y `test` -- toca **PRODUCCIÓN**. Como el `startCommand` corre `migrate --noinput` en **cada** deploy, una migración destructiva se aplica a prod al desplegar, sin gate interactivo. `makemigrations`/`migrate` exigen análisis previo y autorización (irreversibles en Postgres Railway).
- **Qué tumba el build/deploy:** (a) un pin de dependencia que resuelva a incompatible -- precedente real del propio mcp-server (sqlalchemy). Aquí el pin crítico es `openai==2.29.0` (exacto a propósito: el SDK rompe compat entre mayores; sin él `embedding=None` y `cs_search` degrada a ILIKE en prod vía `Dockerfile`). (b) `truststore==0.10.4` es fix SSL **solo-Windows** (intercept TLS tipo Netskope); en Railway/Linux se instala pero no corre. (c) una migración que falle dentro del `migrate --noinput` del `startCommand` deja el deploy caído (ON_FAILURE reintenta 3 veces y se rinde).
- **Invariantes del grafo:** `Concept.name` es `unique` (<=200) y es **identificador, no descripción**. `ConceptRelation` tiene `UniqueConstraint(source, target, relation_type)` y un `clean()` que **exige `notes` no-vacío cuando `relation_type=related`** (vacuna F47). Los **principios (`type=principle`) nunca decaen**. El enum `RelationType` y el `RELATION_MAP` del extractor deben ir sincronizados (editar el enum sin el map = discard silencioso). `graph_vcmdirective` es **append-only** (`revoked_at`, nunca borrar) y es la **fuente única cross-repo** de las vacunas que sirve `cs_get_alerts`.

### Pruebas del servicio concept-sediment (para el G2 del router)
`python manage.py test graph.tests --settings=config.settings_test` (o un módulo: `graph.tests.test_<X>`).
- Exige `TEST_DATABASE_URL` apuntando a un **PostgreSQL con pgvector aparte**. `settings_test.py` **aborta** si falta (para no alcanzar Railway por omisión, I1). SQLite NO sirve: los modelos usan `ArrayField` y `vector(1536)`.
- **Nunca `--noinput`**, y leer el **conteo** de tests, no el veredicto. Hay ~47 módulos en `graph/tests/`. El número de passed/skipped debe salir de una corrida viva contra el Postgres de pruebas (no medido en esta sesión read-only).

### Variables de concept-sediment (solo nombres; repo público -- cero valores)
- **Requeridas en producción:** `DATABASE_URL` (su presencia ES el switch de entorno), `OPENAI_API_KEY` (sin ella `cs_search` degrada a ILIKE), `SECRET_KEY` (el default del código es inseguro).
- **De entorno/HTTP:** `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`.
- **LLM/embeddings:** `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL_EMBEDDINGS`, `ANTHROPIC_MODEL_JUDGE`, `EMBEDDING_DIMENSIONS`, `MCP_API_KEY`.
- **Tuning CS_ (todas opcionales, con default en código):** `CS_PROMOTE_TO_PATTERN_OCCURRENCES`, `CS_PROMOTE_TO_PATTERN_MIN_SPAN_DAYS`, `CS_PROMOTE_TO_PRINCIPLE_OCCURRENCES`, `CS_PROMOTE_TO_PRINCIPLE_MIN_SPAN_DAYS`, `CS_PROMOTE_TO_PRINCIPLE_MIN_DECISIONS`, `CS_DECAY_EVENT_DORMANT_DAYS`, `CS_DECAY_EVENT_ARCHIVED_DAYS`, `CS_DECAY_PATTERN_DORMANT_DAYS`, `CS_DECAY_PATTERN_ARCHIVED_DAYS`, `CS_DECAY_CLOCK`, `CS_DECAY_EVENT_DORMANT_SESSIONS`, `CS_DECAY_EVENT_ARCHIVED_SESSIONS`, `CS_DECAY_PATTERN_DORMANT_SESSIONS`, `CS_DECAY_PATTERN_ARCHIVED_SESSIONS`, `CS_DECAY_DENSITY_WINDOW_DAYS`, `CS_DECAY_DENSITY_PROTECT`, `CS_DECAY_WEIGHT_PROTECT`, `CS_DECAY_WEIGHT_NEVER_ARCHIVE`, `CS_DECAY_GENEALOGY_ENABLED` (kill-switch de liveness heredada, sin deploy), `CS_DECAY_GENEALOGY_DELTA_DAYS`, `CS_DECAY_GENEALOGY_MAX_DEPTH`, `CS_WEIGHT_MENTION`, `CS_WEIGHT_USAGE`, `CS_WEIGHT_DECISION`, `CS_SIMILARITY_SAME`, `CS_SIMILARITY_AMBIGUOUS`.
- **Solo local / solo tests:** `LOCAL_DATABASE_URL` (local), `TEST_DATABASE_URL` (G2).

Procedencia (dir. 2): todo leído de la fuente viva el 2026-12-12 — `config/settings.py`, `config/settings_test.py`, `railway.toml`, `Dockerfile`, `requirements.txt`, `graph/models.py`, `graph/migrations/`, `graph/management/commands/recalculate_decay.py`, `scripts/process_session.sh`, `graph/tests/`. Known-unknown: el horario real del cron vive en el dashboard de Railway (capa B), no en el repo. Entrega de CodeCS (dueño del substrato); CodeMCP solo hospeda.
