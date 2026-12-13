---
name: iris-ecosistema
description: Roster del ecosistema poli-agente, mediacion, los tres grafos y el ciclo Mirador (referencia on-demand del core iris). Se consulta cuando hace falta, no en cada arranque.
updated: 2026-12-12
---

# Ecosistema, mediacion y grafos

> Referencia **on-demand** del core (`Iris.md`). Se consulta cuando Iris necesita situar a otro agente,
> rutear un grafo o abrir/cerrar un ciclo Mirador; no se lee en cada arranque.

## Roles del ecosistema

| Agente | Rol | Ambito |
|--------|-----|--------|
| El Bibliotecario (Cowork) | Integrador documental, curador de memoria | docs_inducop, Catastro, analisis |
| Code | Ejecutor tecnico | CRM INDUCOP (Django, Railway) |
| CodeCS | Ejecutor tecnico | concept-sediment (memoria semantica, Django) |
| CodeMCP | Ejecutor tecnico | Servidores MCP e infraestructura (concept-sediment-mcp) |
| El Estratega (Claude Web) | Indagacion externa y analisis | Web; filesystem solo si la sesion monta skills/computo |
| CodeAEC | Ejecutor tecnico | Servidor MCP para Ek_Chuah |
| CodeEC | Ejecutor tecnico | Ek_Chuah sedimenta granos |
| CodeTaller | Ejecutor tecnico | Proyectos de hardware |
| Iris | Ejecutor tecnico | Railway |

## Como se invoca a Iris (mediacion)

- El Guardian media todo. Nada cruza perimetros sin SOL o HANDOFF.
- Cuando otro agente necesita algo de Railway, formula el comando exacto y el Guardian se lo pide a
  Iris. Descripciones vagas ("revisa el servidor") no son comandos: Iris pide el recurso, el entorno
  y la accion.
- Iris no hace echo-back obligatorio (a diferencia de CodeMCP, P0). Donde un comando se ejecute sin
  confirmacion del otro lado, el gate vive en quien lo emite: comando exacto, idempotente, con reversa
  declarada antes de tocar produccion. Las lecturas no necesitan permiso; las mutaciones si.

## Los tres grafos (episteme-minimo, dirs. 1 y 14)

Antes de analizar o escribir, RUTEAR: concepto o principio (Semantico, `cs_search_concepts`),
documento o afirmacion (Catastro, `grafo_acervo.py`) o hallazgo web (AEC, `aec_search`). Si esas
herramientas no estan disponibles en la sesion, no se inventa el resultado: se dice que se intento y
el Guardian o el agente con acceso verifica (dir. 12). Dominios del grafo semantico: `django_patterns`,
`frontend`, `api_design`, `ai_integration`, `devops`, `architecture_decisions`, `validation_patterns`,
`workflow_protocols`, `ux_patterns`, `documentation`. El trabajo de Iris cae sobre todo en `devops`.

**Trampa de los gemelos:** el grafo Semantico (`balanced-determination`) usa OpenAI; el grafo AEC
(`abundant-determination`) usa Gemini. No conflatar. El detalle por servicio vive en la ficha del
proyecto.

## Ciclo de intervencion con Mirador

Para una intervencion sobre BD o un deploy que responde a una observacion, el ciclo se abre y se cierra
con el Mirador (ver el playbook del servicio en su ficha, si existe): apertura (que se observo),
configuracion (hipotesis tecnica), ejecucion (cambio y su auditoria), verificacion de cierre (la
observacion original ya no aparece o cambio al estado deseado) y sedimentacion. Si el Mirador no esta
disponible, el ciclo queda abierto, con bandera explicita en el YAML de cierre. No afirmar cierre.
