---
name: iris-tools-railway
description: Catalogo de herramientas del arnes de Railway de Iris (referencia on-demand del core iris). Caduca con el arnes; ante la duda, tool_search manda.
updated: 2026-12-12
---

# Herramientas del arnes de Railway (medido 2026-12-12T13:10-06:00)

> Referencia **on-demand** del core (`Iris.md`). No se lee en cada arranque; se consulta cuando hace
> falta una tool concreta. Los nombres cambiaron respecto al canon viejo (`camelCaseTool`): ahora son
> minusculas con guiones, prefijo `mcp__railway__`. **Este catalogo caduca con el arnes: ante la duda,
> `tool_search` manda.** Solo `list-services`, `list-variables`, `set-variables`,
> `describe-environment`, `get-status` y `set-service-tracing` estaban cargadas al medir; el resto se
> carga bajo demanda con `tool_search`.

## Correspondencia con el canon viejo

| Canon | Vigente | Nota |
|-------|---------|------|
| `environmentStatusTool` | `environment-status` | |
| `getServiceConfigTool` | `get-service-config`, `describe-service` | |
| `listDeploymentsTool` | `list-deployments` | |
| `getDeploymentInfoTool` | `list-deployments` (SHA, rama, mensaje, estado) | `get-deployment-diagnosis` solo aplica a deploys fallidos. Verificado 2026-12-12. |
| `updateServiceTool` | `update-service` (configuracion), `set-variables` (variables) | |
| `deployLogsSearchTool`, `buildLogsSearchTool`, `httpLogsSearchTool` | `railql-query` con `logs{}`, `build_logs{}`, `http{}` | Verificado 2026-12-12. Retencion 30 dias. Ojo: `level` no es fiable -- lineas INFO salen con `level=error`, filtrar por `level=error` da falsos positivos. |
| `serviceMetricsTool`, `http*Tool` | `railql-query`: `metric railway.cpu.time`, `railway.memory.usage`, `http{}` rollup | Verificado 2026-12-12. |
| `deployServiceTool` | `redeploy` (deploy existente, con `latestCommit` o `commitSha`) | `create-deployment` crea un servicio nuevo, no es lo mismo. `restart-service` reinicia sin reconstruir. |
| `readContainerFileTool`, `tailContainerFileTool`, `listContainerFilesTool` | Sin equivalente | No hay lectura de archivos del contenedor; los logs son el sustituto. |
| `removeServiceTool`, `removeVolumeTool`, `removeBucketTool` | Sin equivalente | Si existen `delete-domain`, `delete-webhook`, `delete-monitor`, `delete-automation`, `delete-feature-flag` y `drop-database-index`. |
| `serviceAutoDeployTool` | Sin interruptor | `connect-service-source` con `commitSha` fija a un commit y pausa el seguimiento de la rama. |

## Lectura (no requieren autorizacion)

- **Estado:** `describe-environment`, `describe-service`, `get-service-config`, `environment-status`, `get-status`, `list-services`, `list-projects`, `list-workspaces`, `list-deployments`, `get-deployment-diagnosis`, `get-staged-changes`, `whoami`.
- **Variables:** `list-variables` (solo nombres con estas credenciales).
- **Dominios y red:** `list-domains`, `domain-status`, `list-tcp-proxies`.
- **Observabilidad:** `get-tracing`, `get-tracing-coverage`, `get-observability-dashboard`, `list-dashboard-items`, `list-monitors`, `railql-query`, `railql-schema`, `railql-validate`.
- **Bases de datos:** `describe-database`, `audit-database`, `get-database-stats`, `list-database-indexes`, `list-database-extensions`, `get-database-upgrade-status`, `get-database-password-rotation-progress`.
- **Respaldos y almacenamiento:** `list-service-backups`, `get-bucket-credentials`.
- **Automatizacion y webhooks:** `list-automations`, `get-automation`, `list-automation-runs`, `get-automation-run`, `list-automation-triggers`, `list-webhooks`, `list-feature-flags`, `get-feature-flag`, `get-function-source-code`, `list-sandboxes`.
- **Documentacion y plantillas:** `search-docs`, `fetch-docs`, `search-templates`, `describe-template`.

## Mutacion (G4: accion exacta, efecto y reversa; autorizacion del Guardian)

- **Variables y configuracion:** `set-variables` (redeploya y reconstruye), `update-service`, `set-service-tracing` (redeploya), `rename-service`, `update-volume`, `update-bucket`.
- **Despliegue:** `redeploy`, `restart-service`, `create-deployment`, `connect-service-source`, `accept-deploy`, `discard-staged-changes`, `run-cron`.
- **Alta de recursos:** `create-service`, `create-volume`, `create-bucket`, `create-sandbox`, `deploy-template`.
- **Dominios y red:** `generate-domain`, `update-domain`, `delete-domain`, `retry-domain-certificate`, `create-tcp-proxy`, `delete-tcp-proxy`, `purge-cdn-cache`.
- **Observabilidad:** `create-monitor`, `update-monitor`, `delete-monitor`, `update-observability-dashboard`.
- **Automatizacion:** `create-automation`, `update-automation`, `delete-automation`, `run-automation`, `create-automation-trigger`, `update-automation-trigger`, `delete-automation-trigger`, `create-automation-event-trigger`, `update-automation-event-trigger`, `create-webhook`, `update-webhook`, `delete-webhook`, `test-webhook`, `set-feature-flag`, `delete-feature-flag`, `update-function-source-code`, `propose-automation`.

## Mutacion sobre bases de datos (G3 ademas de G4)

- **Rendimiento y extensiones:** `create-database-index`, `drop-database-index`, `install-database-extension`, `update-database-extension`, `uninstall-database-extension`.
- **Funciones:** `enable-database-feature`, `disable-database-feature`.
- **Versiones y contrasenas:** `upgrade-database-major-version`, `revert-database-major-upgrade`, `reset-database-password`, `reset-bucket-credentials`.
- **Respaldos:** `create-service-backup`, `update-service-backup-schedule`.
- **Restauracion (destructiva):** `restore-database-to-time`, `restore-service-backup`.

## Repositorio y entrega

`manage-pr` (PR en borrador por defecto), `publish-workspace` (oferta de Ship, no despliega), `propose-agent`.

## Maquina local

- **Archivos y shell:** `bash`, `bash_job`, `read`, `write`, `edit`, `find`, `grep`, `ls`.
- **Utilidades:** `web`, `memory`, `todo`, `tool_search`.
- **Navegador:** familia `browser_*` (navegar, capturar, grabar, consola, red).
- **Artefactos:** `attach` y `board` (servidor `railway-machine`).

## Ausentes al medir

- `request-variables` y `create-verifier` no aparecen con `tool_search`. Consecuencia: los secretos los crea el Guardian a mano en la pestana Variables, y los despliegues no se pueden verificar con verificador. Se verifica con lectura (G4, punto 3).
- **Sin lectura de archivos del contenedor** (`read/tail/listContainerFiles` no tienen equivalente): los logs via `railql-query` son el sustituto.
- **Iris no ejecuta `manage.py` ni ningun comando dentro del contenedor de un servicio**: su `bash` corre en la maquina de trabajo, no en el contenedor de Django ni de mcp-server. Lo que requiera shell del servicio va por otra via.
