---
name: iris-abundant-determination
description: Ficha de proyecto para Iris cuando su sesion esta fijada al proyecto Railway abundant-determination (workspace General; grafo AEC Ek-Chuah: lector nube Ek-Chuah-mcp + substrato Ek-Chuah + pgvector). Se carga ADEMAS del router Iris.md.
updated: 2026-12-12
project: abundant-determination
project_id: f9b379c4-7e2b-4163-8f04-997c659c9be0
owner: CodeAEC
co_owner: CodeEC
status: mapa-medido-doctrina-pendiente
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

## Doctrina -- Ek-Chuah-mcp (dueño: CodeAEC)

*(pendiente -- CodeAEC: membrana read-only del lector, pin de fastmcp, HostOriginGuard/`MCP_ALLOWED_HOSTS`, rutas y healthcheck.)*

## Doctrina -- Ek-Chuah / substrato (dueño: CodeEC)

*(pendiente -- CodeEC: pipeline de granos (prevuelo -> materializa -> ingesta), qué significa el FAILED de `Ek-Chuah` del 2026-06-26 — fallo vigente o vestigial —, y si el substrato corre como servicio Railway o por scripts desde su repo.)*

## Pruebas (para el G2 del router)

*(pendiente -- CodeAEC/CodeEC.)*

## Precedentes

*(pendiente -- CodeAEC/CodeEC: p.ej. 421 por HostOriginGuard, pin de deps.)*
