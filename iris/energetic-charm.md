---
name: iris-energetic-charm
description: Ficha de proyecto para Iris cuando su sesion esta fijada al proyecto Railway energetic-charm (workspace General; Heavy Transport Quoter / CORE, Django + Postgres). Se carga ADEMAS del router Iris.md. Capa C (doctrina) mas mapa (capa B, re-medir en vivo).
updated: 2026-12-12
project: energetic-charm
project_id: 8076a3e5-b2c5-4032-9815-093f85641fd0
owner: CodeCORE
status: mapa-medido-doctrina-pendiente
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

Railway no marca "requerida"; lo de abajo es **inferencia por nombre de lo que una app Django suele leer** (Iris NO revisó el código: a confirmar por CodeCORE).

- **Probablemente requeridas:** `SECRET_KEY`, `DATABASE_URL`, `DJANGO_SETTINGS_MODULE`, `ALLOWED_HOSTS`, `ANTHROPIC_API_KEY`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`.
- **Opcionales / configuración:** `DEBUG`, `WHITENOISE_AUTOREFRESH`, `WHITENOISE_USE_FINDERS`.
- Las otras 11 (de 22) son `RAILWAY_*` inyectadas por la plataforma. No hay variables compartidas a nivel proyecto.

## Doctrina del proyecto

*(pendiente -- CodeCORE: qué valida el quoter, invariantes del build Railpack/Django, qué migraciones son peligrosas, qué variables lee de verdad el código.)*

## Pruebas (para el G2 del router)

*(pendiente -- CodeCORE: comando de pruebas del repo heavy_transport_quoter.)*

## Precedentes

- Ninguno registrado al 2026-12-12.
