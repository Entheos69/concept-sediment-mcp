---
name: iris-modest-cooperation
description: Ficha de proyecto para Iris cuando su sesion esta fijada al proyecto Railway modest-cooperation (workspace General; app qr-reader-app). Se carga ADEMAS del router Iris.md. Capa C (doctrina) mas mapa (capa B, re-medir en vivo).
updated: 2026-12-12
project: modest-cooperation
project_id: 44e68dea-750f-461a-82d2-d5348349c8cd
owner: <PENDIENTE: asignar agente dueno>
status: mapa-medido-doctrina-pendiente
---

# Ficha Iris -- proyecto modest-cooperation

> Mapa medido por Iris el 2026-12-12; doctrina y dueño pendientes. El protocolo universal vive en
> `Iris.md` (router). Los datos de mapa CADUCAN: `describe-environment` / `describe-service` mandan.

## Mapa del proyecto (medido 2026-12-12; re-medir antes de citar)

Proyecto `modest-cooperation` (workspace General), `RAILWAY_PROJECT_ID 44e68dea-750f-461a-82d2-d5348349c8cd`.
Entorno único: `production` (`da803f8a-da1d-494a-b6e2-f5f5b067ba3d`). Sin cambios staged.

| Servicio | Tipo | Repo y rama | Notas |
|----------|------|-------------|-------|
| qr-reader-app | web | Entheos69/qr-reader-app, `main` | Escucha en el puerto 8080. Build Railpack. Región us-west2, 1 réplica. Sin cron. |

- **Dominio público:** https://qr-reader-app-production.up.railway.app . Sin proxies TCP.
- **Bases de datos / cachés / volúmenes / buckets:** ninguno. Ningún servicio comparte estado.
- **Último deploy medido:** SUCCESS, 2026-08-05 00:32 UTC (2026-08-04 18:32 -06:00).

## Variables (solo nombres)

qr-reader-app tiene 11 variables, **todas inyectadas por Railway** (no hay definidas por el usuario ni compartidas): `RAILWAY_ENVIRONMENT`, `RAILWAY_ENVIRONMENT_ID`, `RAILWAY_ENVIRONMENT_NAME`, `RAILWAY_PRIVATE_DOMAIN`, `RAILWAY_PROJECT_ID`, `RAILWAY_PROJECT_NAME`, `RAILWAY_PUBLIC_DOMAIN`, `RAILWAY_SERVICE_ID`, `RAILWAY_SERVICE_NAME`, `RAILWAY_SERVICE_QR_READER_APP_URL`, `RAILWAY_STATIC_URL`.

- Qué variables requiere realmente la app no se sabe desde Railway (la plataforma no guarda "requerida"): se mira en el código del repo. **Pendiente** de que su dueño lo confirme.

## Doctrina del proyecto

*(pendiente -- el agente dueño: qué expone, invariantes del build Railpack, qué variables lee la app del repo, qué tumbaría el deploy.)*

## Pruebas (para el G2 del router)

*(pendiente -- el agente dueño: comando de pruebas, si existe.)*

## Precedentes

- Ninguno registrado al 2026-12-12.
