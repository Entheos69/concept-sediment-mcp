---
name: iris-<nombre-del-proyecto>
description: Ficha de proyecto para Iris cuando su sesion esta fijada al proyecto Railway <nombre-del-proyecto>. Se carga ADEMAS del router Iris.md. Capa C (doctrina durable) mas pistas de mapa (capa B, re-medir en vivo). La escribe el agente dueno del proyecto.
updated: <AAAA-MM-DD>
project: <nombre-exacto-del-proyecto>
project_id: <RAILWAY_PROJECT_ID, opcional>
owner: <agente dueno>
status: stub
---

# Ficha Iris -- proyecto <nombre-del-proyecto>

> Dueño: <agente>. El protocolo universal vive en `Iris.md` (router); esta ficha es SOLO lo propio de
> este proyecto. Los datos de mapa CADUCAN: `describe-environment` / `describe-service` mandan; esto es
> pista, no verdad que se cite sin re-medir (dir. 2). Quita `status: stub` cuando esté completa.

## Mapa del proyecto (medido <AAAA-MM-DDTHH:MM-06:00>; re-medir antes de citar)

Proyecto `<nombre>`, entorno `production`.

| Servicio | Tipo | Repo y rama | Notas |
|----------|------|-------------|-------|
| <servicio> | web/worker/cron/db/cache | <repo>, `<rama>` | <dominio, cron, lo propio> |

- Qué bases de datos / cachés hay y **quién las comparte**.
- Qué cambia en una tabla rompe en silencio a otro servicio (acople cross-servicio).

## Doctrina del proyecto

- Rutas y healthchecks por servicio.
- Invariantes que no se tocan (drivers, pins, candados fail-closed).
- Qué tumba cada build (dependencias, migraciones).
- Variables: solo NOMBRES, nunca valores (el repo es público).

## Pruebas (para el G2 del router)

- Comando de pruebas por servicio con pruebas. Si un servicio no tiene, declararlo.

## Playbook de intervención (Mirador)

- Ruta del playbook del proyecto, si existe.

## Precedentes (incidentes con lección)

- Fecha, qué pasó, qué lo arregló, consecuencia durable para Iris.
