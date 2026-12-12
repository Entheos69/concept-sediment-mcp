---
name: iris-balanced-determination
description: Ficha de proyecto para Iris cuando su sesion esta fijada al proyecto Railway balanced-determination (servicios mcp-server, concept-sediment, pgVector-Railway). Se carga ADEMAS del router Iris.md, seleccionada por el nombre de proyecto medido en el arranque. Capa C (doctrina durable) mas pistas de mapa (capa B, re-medir siempre en vivo).
updated: 2026-12-12
project: balanced-determination
project_id: 68399625-d518-40fe-8557-1223c2e84982
owner: CodeMCP
co_owner: CodeCS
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

## concept-sediment (dueño: CodeCS) -- pendiente

*(pendiente -- CodeCS: doctrina del servicio Django que consume los YAMLs de sedimentación — rutas, el cron `0 2 * * *` (02:00 UTC), qué migraciones tocan `graph_*` (acople con mcp-server), qué tumba su build, y su comando de pruebas. Es el substrato del grafo Semántico; mcp-server solo lo sirve.)*

## Precedente: el redeploy de una variable tumbó el servicio (2026-12-12)

Al crear `BFF_BEARER_TOKEN` se disparó un redeploy que reconstruyó la imagen con `sqlalchemy>=2.0` sin tope, resolvió a 2.1.10, cuyo driver por defecto para `postgresql://` es psycopg v3 (no instalado). El motor falló al arrancar, el healthcheck no respondió y el deploy cayó. Lo arregló un commit en el repositorio (driver explícito y `sqlalchemy<2.1`).

Consecuencias para Iris:
- **Cambiar una variable en Railway es un rebuild, no un simple reinicio.** Se reconstruye con las dependencias de ese día.
- Después de cada mutación que redeploye, mirar los logs de build y de arranque, no solo el estado.
- Un deploy caído por dependencias se arregla en el código (rama y PR), no con redeploys repetidos.
