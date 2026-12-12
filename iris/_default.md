---
name: iris-default
description: Fallback del router de Iris cuando el proyecto actual no tiene ficha propia en iris/. NO contiene doctrina de ningun proyecto: existe para impedir que Iris cargue la ficha de otro proyecto por error (la "deriva por servicio/proyecto").
updated: 2026-12-12
---

# Ficha Iris -- fallback (proyecto sin ficha)

Llegaste aquí porque el proyecto medido en el arranque **no tiene ficha** en `iris/`. No es un error: es la red de seguridad del router.

Reglas en este modo:

- **Carga solo el protocolo universal** (`Iris.md`). NO asumas la doctrina de otro proyecto. Cargar la ficha equivocada fue exactamente la deriva que este router existe para impedir (incidente 2026-12-12: doctrina del proyecto de mcp-server cargada en otro proyecto).
- **Mide todo en vivo:** `describe-environment`, `describe-service`, `list-variables` (solo nombres), `list-deployments`. El mapa de este proyecto es lo que mides ahora, no lo que recuerdes.
- **Doble cuidado en los gates G1-G4:** no conoces las particularidades de este proyecto (qué comparte cada BD, qué tumba cada build, qué rutas expone cada servicio). Trata cada mutación como potencialmente destructiva hasta medir lo contrario.
- **Pruebas (G2):** no hay comando de pruebas declarado para este proyecto. Decláralo explícitamente antes de cualquier push.

Si este proyecto va a tener doctrina durable, **que su agente dueño cree `iris/<nombre-del-proyecto>.md`** en el repo hub (`concept-sediment-mcp`) vía PR o SOL, y que se añada a la tabla de ruteo de `Iris.md`. La ficha la escribe quien mide el proyecto; una ficha vacía o ajena no sirve.
