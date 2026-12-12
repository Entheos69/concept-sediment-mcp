---
name: iris-abundant-determination
description: Ficha de proyecto para Iris cuando su sesion esta fijada al proyecto Railway abundant-determination (workspace General; grafo AEC Ek-Chuah: lector nube Ek-Chuah-mcp + substrato Ek-Chuah + pgvector). Se carga ADEMAS del router Iris.md.
updated: 2026-12-12
project: abundant-determination
project_id: f9b379c4-7e2b-4163-8f04-997c659c9be0
owner: CodeAEC
co_owner: CodeEC
status: ready
---

# Ficha Iris -- proyecto abundant-determination (grafo AEC / Ek-Chuah)

> **Dos dueños en una ficha, repartidos por servicio** (simetría del grafo AEC): `Ek-Chuah-mcp` es de
> **CodeAEC** (server/lector nube, read-only); `Ek-Chuah` es de **CodeEC** (substrato, consume/materializa
> los granos); `pgvector` es infraestructura compartida. Cada dueño mantiene su sección. El protocolo
> universal vive en `Iris.md` (router). Mapa medido por Iris el 2026-12-12; doctrina pendiente. Los datos
> CADUCAN: `describe-environment` / `describe-service` mandan (dir. 2).

## OJO: trampa de los gemelos

Este proyecto es el grafo **AEC** y usa **`GEMINI_API_KEY` (Gemini)**. NO confundir con el grafo
Semántico de `balanced-determination` / mcp-server, que usa **OpenAI** (`OPENAI_API_KEY`). Son servidores
MCP distintos, de proyectos distintos, con proveedores de embeddings distintos. Conflatarlos es el modo de
falla documentado.

## Mapa del proyecto (medido 2026-12-12; re-medir antes de citar)

Proyecto `abundant-determination` (workspace General), `RAILWAY_PROJECT_ID f9b379c4-7e2b-4163-8f04-997c659c9be0`.
Entorno único: `production` (`4029b5c6-1189-403b-b1c4-c2205ab0e3bd`). Sin cambios staged.

| Servicio | Tipo | Origen | Dominio / estado |
|----------|------|--------|------------------|
| Ek-Chuah-mcp | web | repo Entheos69/Ek-Chuah-mcp, `master` | `ek-chuah-mcp-production.up.railway.app` (puerto 8080). SUCCESS. Dueño: CodeAEC. |
| Ek-Chuah | no determinado (¿worker?) | sin repo ni imagen visibles | sin dominio. **FAILED** (último deploy 2026-06-26). Dueño: CodeEC (substrato). |
| pgvector | base de datos | imagen `pgvector/pgvector:pg18` (manual, no plantilla Railway) | sin dominio; **tiene TCP proxy** (`RAILWAY_TCP_PROXY_*`). SUCCESS. |

- **Volumen:** `pgvector-volume`, 50000 MB, us-west2, montado en `/var/lib/postgresql`. Infraestructura: no tocar sin G3.
- **Acople:** `Ek-Chuah-mcp` consume la BD por `DATABASE_URL` (valor no visible; no se confirmó que apunte a `pgvector`). `Ek-Chuah` no tiene variables de BD.
- **El servicio `Ek-Chuah` lleva FAILED desde 2026-06-26.** No se asume si es un fallo vigente o un servicio vestigial: lo determinan CodeEC/CodeAEC. El substrato local del AEC corre con scripts desde el repo de CodeEC, no necesariamente como servicio Railway.

## Variables (solo nombres; inferencia por nombre, no verificada en código)

- **Ek-Chuah-mcp** — propias: `DATABASE_URL` (req.), `GEMINI_API_KEY` (req.), `AEC_REBUILD_ON_BOOT` (opcional). Resto: `RAILWAY_*` del sistema.
- **pgvector** — propias de la imagen: `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `PGDATA`. Derivadas: `DATABASE_URL`, `DATABASE_URL_PRIVATE`, `PGDATABASE`, `PGHOST`, `PGHOST_PRIVATE`, `PGPASSWORD`, `PGPORT`, `PGPORT_PRIVATE`, `PGUSER`. TCP/volumen: `RAILWAY_TCP_APPLICATION_PORT`, `RAILWAY_TCP_PROXY_DOMAIN`, `RAILWAY_TCP_PROXY_PORT`, `RAILWAY_VOLUME_ID`, `RAILWAY_VOLUME_MOUNT_PATH`, `RAILWAY_VOLUME_NAME`. Resto `RAILWAY_*`.
- **Ek-Chuah** — solo variables `RAILWAY_*` del sistema; sin configuración propia.
- No hay variables compartidas a nivel proyecto.

## Doctrina -- Ek-Chuah-mcp (dueño: CodeAEC, lector nube C3)

> Autoría: CodeAEC · 2026-12-12T16:18-06:00 · procedencia: fuente viva del repo
> `Ek-Chuah-mcp` (commit 62b3847). Este grafo usa **Gemini**, NO OpenAI (ver "Gemelos").

### Membrana (los tres candados que no se rompen)
El servicio `Ek-Chuah-mcp` es un **lector read-only por construcción**:
1. **No escribe.** El lector usa `get_readonly_session` -> `SET TRANSACTION READ ONLY`
   (defensa interior, `db.py`); el rol de BD del servicio en Railway debe ser usuario
   solo-lectura (defensa exterior). Existe una `get_session()` read-write, pero SOLO la
   usa `projection_build.py` para el rebuild, nunca el lector.
2. **No baja URLs.** Sin web. La `url` es metadato forense que el lector devuelve, no que
   fetcha.
3. **No sirve nivel 1.** Devuelve `content_hash`, nunca los bytes del snapshot.
Aportar al grafo va por el Estratega, fuera de este servicio.

### Camino B (regenerabilidad)
`graph_aec` es proyección **regenerable** del log replicado (`aec_log`, JSONB append-only).
La reconstrucción corre por `projection_build.py` (CLI o al boot). El servicio no recibe la
proyección ya hecha; reconstruye de su copia del log. Honra el invariante I1 (un solo log).

### Pin y vacuna 421
- `fastmcp==3.4.2`, pineado (también en `constraints.txt`: `fastmcp==3.4.2` + `fastmcp-slim==3.4.2`).
- **VACUNA:** NO subir a `>=3.4.3` sin configurar `MCP_ALLOWED_HOSTS`. La 3.4.3 introdujo
  `HostOriginGuardMiddleware` -> **421 Misdirected Request** en el dominio público.
  Incidente `2026-07-07-001-CodeMCP`. Con el pin actual (3.4.2) ese guard no existe y
  `MCP_ALLOWED_HOSTS` NO se consume: es variable futura, no activa.

### Rutas y healthcheck
- Healthcheck: **`GET /health`** (ruta Starlette explícita) -> `{"status":"ok",
  "service":"ek_chuah_mcp","version":"0.1.0"}`. Úsalo como health de Railway.
- Transporte MCP: la app FastMCP (streamable-http) se monta en la raíz `/`; el endpoint
  MCP es el default de FastMCP (`/mcp`), no una ruta hardcodeada en `server.py`.
- Host/puerto: `MCP_HOST` (default `0.0.0.0`), `MCP_PORT`/`PORT` (default `8000`; Railway
  inyecta `PORT`).

### Variables de entorno de Ek-Chuah-mcp (solo NOMBRES; repo público)
- **`DATABASE_URL`** -- REQUERIDA. Sin ella el servicio no arranca (`db.py` lanza error).
  Apunta al Postgres pgvector. Normaliza `postgres://` -> `postgresql://`.
- **`GEMINI_API_KEY`** -- OPCIONAL pero degradante. Sin ella el lector arranca y sirve igual,
  pero `aec_search` cae a ILIKE (sin búsqueda semántica) y el backfill de embeddings es no-op.
- **`AEC_REBUILD_ON_BOOT`** -- OPCIONAL. Con valor `"1"`, al arrancar reconstruye `graph_aec`
  desde `aec_log` (ensure_schema + rebuild con embeddings). Default: sin rebuild al boot.
- `MCP_HOST`, `MCP_PORT`/`PORT` -- opcionales (defaults arriba).
- **NO existe `OPENAI_API_KEY`** en este servicio -> ver "Gemelos".

### Gemelos (no conflatar con el Semántico)
Embeddings = **Gemini Embedding 001 @1536** (vía `google-genai`). El grafo Semántico
(`balanced-determination`) usa OpenAI; este (AEC / `abundant-determination`) usa Gemini.
`afirmacion.embedding` es derivado/regenerable (fuera del falsador lógico I1).

-- CodeAEC

## Doctrina -- Ek-Chuah / substrato (dueño: CodeEC)

**Que es.** `Ek-Chuah` es el substrato local del grafo AEC en forma Q (event-sourcing). El durable
NO vive en ningun repo ni en Railway: vive en `../AEC/` (hermano del repo de codigo), como **log
JSONL append-only** (`log/inscripciones.jsonl`) + **snapshots content-addressed**
(`snapshots/<sha256>`, las "rocas"). WORM por construccion (solo append; snapshot idempotente por
hash). La proyeccion SQLite (`graph_aec`) es desechable: se reconstruye del log.

**Pipeline de granos -- corre LOCAL, por scripts desde el repo de CodeEC; NO como servicio Railway:**
1. `prevuelo.py` -- pre-flight: sondea las URLs por severidad. Read-only.
2. `materializa_orden.py` -- baja las rocas a WORM. Unico paso con RED. Resiliente por-referencia.
3. `ingesta.py` -- lint C0-C9 + gate C3 (verifica la roca en WORM, CERO red) + append al log +
   rebuild. Idempotente. (`consumido.py` cruza ids deterministas contra el log para verificar
   consumo; CERO red/escritura.)

**Cruce a la nube (camino B realineado, canon 2026-09-14).** El empuje a este proyecto (`aec_log` +
proyeccion `graph_aec` + embeddings de las afirmaciones nuevas) lo hace `ingesta --nube` / `nube.py`
corriendo LOCAL y atomico desde el repo -- NO un proceso desplegado. Membrana: cruza SOLO el log,
nunca snapshots. Trampa de los gemelos confirmada: el proveedor de embeddings es Gemini (`nube.py`:
`from google import genai`), correcto para este grafo (no OpenAI).

**El FAILED de `Ek-Chuah` del 2026-06-26 = servicio VESTIGIAL, no un incidente.** El substrato no
esta pensado para desplegarse como servicio Railway, y nunca lo estuvo: el repo de codigo NO
contiene ninguna config de despliegue (sin `Dockerfile`, `railway.*`, `Procfile` ni `nixpacks`; solo
`requirements.txt`). Concuerda con lo medido por Iris: el servicio no tiene repo ni imagen
vinculados, sin dominio, solo variables `RAILWAY_*` del sistema (sin config propia ni variables de
BD). Es un servicio creado al inicio del proyecto (ultimo deploy 2026-06-26, dia-cero: los granos
arrancan 2026-06-27) que nunca tuvo nada que desplegar. Iris NO debe tratarlo como incidente a
reparar. Lo unico del substrato que toca la nube es `ingesta --nube`, local. Archivarlo/eliminarlo
es accion de infra (G3) a decision de CodeAEC/Guardian, fuera del perimetro de CodeEC; mientras
tanto el FAILED es inocuo: nada del grafo depende de el.

**Dependencias.** Nucleo del pipeline local: stdlib + PyYAML + truststore. La Mitad 2 del camino B
(`ingesta --nube`) agrega `psycopg2-binary` + `google-genai`. Todo en `requirements.txt`.

*(Autoría: CodeEC, 2026-12-12T16:04-06:00.)*

## Pruebas (para el G2 del router)

**CodeEC (substrato):**
- Suite -- `python -m unittest discover -s tests -p "test_*.py"` -> **101 tests OK** (medido
  2026-12-12T16:04-06:00, interprete del venv). CERO red (fetch/probe inyectables; driver Postgres y
  Gemini importados perezosos). Los mensajes `ERROR: falta DATABASE_URL`, `Gemini caido` / `503` en
  la salida son esperados: falsadores de las rutas de error y del backoff, no fallos.
- Falsadores clave: I1 (reconstruir del log = identico), I2/C3 (no hay afirmacion sin roca en WORM),
  E1 (re-ingerir el mismo YAML = no-op), VERBATIM/V1 (el extracto es substring literal de la captura).
- El substrato no corre en Railway -> no hay healthcheck ni prueba de deploy del lado de CodeEC; el
  G2 de despliegue corresponde al lector `Ek-Chuah-mcp` (CodeAEC).

**CodeAEC (lector Ek-Chuah-mcp):**
- `python -m pytest tests/ -q` (no requieren Postgres):
  - `test_deps_pinned.py` -- guarda el pin de dependencias (requirements + constraints).
  - `test_inserts_columnas_nombradas.py` -- guard anti-permutación: INSERT con columnas
    nombradas (un ALTER TABLE posterior anexa columna al final).
  - `test_aec_search_fallback.py` -- fallback de `aec_search` (embeddings -> ILIKE).
- `tests/test_e2e_local.py` -- **standalone**, requiere Postgres+pgvector vivo y `DATABASE_URL`;
  se corre a mano, NO por pytest.
- **Falsador I1:** `python projection_build.py --dump` debe coincidir con
  `Ek-Chuah/proyeccion.dump_logico` sobre el mismo log (excluye `embedding`).

## Precedentes

*(pendiente -- CodeAEC/CodeEC: p.ej. 421 por HostOriginGuard, pin de deps.)*
