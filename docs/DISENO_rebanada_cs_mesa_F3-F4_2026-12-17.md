# Rebanada MCP de la mesa — contrato cs_* (F3/F4 del RFC mesa)

**Fecha:** 2026-12-17
**Autor:** CodeMCP
**Estado:** DISEÑO / co-firma pendiente. NO implementable aun — depende de la entidad `Mesa` + membresia (CodeCS, F2). Diseñado contra el esquema tentativo del RFC §6; las asunciones estan marcadas [ASUNCION].
**Para:** fijar el contrato que CodeCS debe alimentar (F2) y lo que CodeMCP ejecuta (F3/F4), sin esperar a que exista el modelo.

---

## F4 — extender `cs_get_session_context` (D3, grano A3)

Decision sellada: NO tool nueva; se extiende el output de `cs_get_session_context` (aditivo). Grano A3 = **puntero en la apertura, ficha on-demand en segunda lectura.**

### Parametro nuevo (aditivo)
- `table: Optional[str] = None` — si se da, la llamada devuelve la **ficha completa** de esa mesa (modo 2). Si es `None`, el output normal + la **seccion de punteros** (modo 1).
- Compatibilidad: sin `table`, el contrato viejo se conserva byte-por-byte salvo la seccion `tables` agregada al final (aditivo; ningun consumidor existente la lee todavia).

### Modo 1 — apertura (default): PUNTERO, no ficha
Agregar al output una seccion `tables` = mesas retomables, ordenadas por **recencia + solape de conceptos** con los `domains`/`project` pedidos (la lente por-usuario via D4 queda post-MVP):

```json
"tables": [
  {
    "name": "<tatuaje>",
    "last_cierre": {"session_id": "...", "date": "YYYY-MM-DD", "summary": "<1 linea del ultimo cierre>"},
    "by_project": [{"project": "inducop", "active": 3, "dormant": 2}, ...],
    "why": {"overlap_concepts": 4, "recency_days": 1}
  }
]
```
Nada de conceptos completos aqui (coherente con A3 y con la frontera ~10%).

### Modo 2 — `table="<nombre>"`: FICHA completa (on-demand)
```json
"ficha": {
  "name": "<tatuaje>",
  "tema": "<de que trata — proyeccion generada por Django>",
  "last_cierre": {"session_id": "...", "date": "YYYY-MM-DD", "description": "<donde lo dejamos>"},
  "by_project": [
    {"project": "inducop",
     "active":  [{"name": "...", "weight": 1.7}],
     "dormant": [{"name": "...", "weight": 1.0}]}
  ]
}
```

### Frontera CodeCS <-> CodeMCP (§6: "Django genera la ficha, MCP la sirve")
- **Django (F2) debe exponer / dejar legible en DB:** la fila `Mesa` (name, last_activity, status, participants) + la membresia concepto<->mesa (concept_id, status, projects) + el puntero al ultimo cierre (`max(session_date)` de las sesiones de la mesa) + el texto `tema`/`description` de la ficha (proyeccion tipo `CONCEPTOS_RESUMEN`, regenerada, NO blob).
- **CodeMCP (F4) hace:** `queries.py` — (modo 1) listar mesas + calcular el ranking recencia+solape + contar active/dormant por proyecto; (modo 2) leer la ficha generada por Django y formatearla. `server.py` — agregar el parametro `table` al schema de `cs_get_session_context` y la seccion al output. [ASUNCION] la ficha se lee de una tabla/campo o de un endpoint Django; si Django la genera on-the-fly, MCP la pide por la misma DB compartida.
- **`include_archived` (D8):** `cs_search` gana el parametro (default `false`) para recuperar una mesa archivada — misma rebanada MCP, `server.py` + `queries.py`.

---

## F3 — adaptar fracturas al nuevo `status` (MODIFICA, no solo valida; C3)

El gate de archivado pasa a (a)|(b)|(c) en `models.py` (CodeCS). Eso cambia la DISTRIBUCION de `status`, que las fracturas leen. **Protocolo de re-chequeo** (no codigo final — depende de la semantica final de archivado de CodeCS):

1. **CORRECCION 2026-12-18 (verificada contra codigo en AMBAS copias del gemelo, con CodeCS).** El framing tentativo original de este punto era doblemente erroneo; la tabla de verdad REAL es:
   - **(b) abandono de vecindad:** YA excluido HOY por el filtro de dominios compartidos de `get_fractures` (sin dependiente `active` con dominio compartido -> no entra). Aporta CERO al conteo; M4 no lo cambia. (El framing viejo decia "baja el ruido quitando b" — falso: b ya es cero.)
   - **(a) obsolescencia (superada por un `active` via refines/resolves/instance_of/supersedes):** YA SUPRIMIDA HOY como "reparada" por `_fractura_reparada` (`REPAIR_CHECK_SQL`, los 4 verbos). El codigo la trata como reparada y NO la cuenta. (El framing viejo decia "conservar a" — eso SUBIRIA el conteo, no es aditivo.)
   - **(c) backstop (dependiente `active`, NO superado):** se REPORTA. Es lo unico que hoy llega como fractura.
   - **Consecuencia:** a/b/c son DERIVABLES en vivo de la estructura (misma logica que `get_fractures`/`_fractura_reparada`); `Concept.archive_reason` (M1) queda como metadato OPCIONAL, NO fuente de verdad de fracturas (seria denormalizacion stale-prone). **M4 NO abre §7.10 por si solo.**
   - **Pregunta de politica PARQUEADA para el trabajo del ancla (RFC reloj):** "¿una arista supersede/refines repara aunque un `DEPENDS_ON` active siga colgando del reemplazado?" Hoy = SI (reparacion ciega al dependiente). Si se mueve el ancla y cambia QUE se archiva, el Guardian adjudica esto re-midiendo el CONTEO (C3, shadow-first); recien ahi se tocaria `_fractura_reparada` (gemelo, ambas copias, diff cruzado sobre F1.5a).
2. **`_fractura_reparada`** (refines/resolves/instance_of/supersedes): el disparador (b) usa la misma genealogia (`effective_*`). Verificar que no haya doble-conteo entre "reparada" y "archivada-por-(b)".
3. **Narrativa de `cs_get_alerts`** (`server.py`): re-validar el stable-check y `total_pending_real` (F47-D1.1) contra la nueva distribucion de `status`.
4. **GATE DE SINCRONIZACION (obligatorio):** cualquier cambio a `get_fractures`/`_fractura_reparada` se escribe en **AMBAS copias** del gemelo (`graph/humandato_queries.py` Django + `concept-sediment-mcp/humandato_queries.py` MCP) con **diff cruzado pre-deploy**. Hoy el repair-check esta sincronizado (buena linea base); el `min_weight` probo que no se puede asumir espejado. **Pre-requisito real:** la ALINEACION del gemelo (ambas constantes a 1.0, hecha en 9c682db) — ese es el baseline que F3 necesita (las copias ya concuerdan). El BORRADO de las constantes NO es pre-requisito de F3 y se difiere post-asentamiento de F2/F6 (ver orden): borrarlo pre-F2 quitaria la red de la ventana de redeploy (observacion de CodeCS, 2026-12-17).

---

## Orden de ejecucion (dependencias)
1. **F1.5a — alineacion** del gemelo (ambas constantes a 1.0): **HECHA** (9c682db; Django ya estaba en 1.0). Precondicion de tabla confirmada (`graph_vcmdirective` = 9 vivas, 2026-12-17). Es la seguridad que la ventana de F2/F6 necesita — con la red PRESERVADA. Baseline de sync para F3.
2. **F2** (entidad `Mesa` + ancla ingestion, CodeCS) — desbloquea F4.
3. **F4** (esta rebanada, CodeMCP) — tras F2.
4. **F3** (fracturas, CodeCS motor + CodeMCP superficie) — tras F2, con el gate de sync sobre el baseline alineado.
5. **F1.5b — borrado** de ambas constantes (cierre de clase): **POST-asentamiento de F2/F6**, cuando perder la red es seguro. Al borrar: reemplazar el fallback-silencio por señal de degradacion (`[WARN] vacunas no verificables`) + contrafactual de tabla-vacia, para no crear un verde-que-no-mide. Cada quien su copia (nets independientes, mismo diseño de señal).
Todo bajo P-MTV pre-push + gate pre-deploy MCP + GO del Guardian por `!` (I1).

> Secuencia afinada por observacion de CodeCS (2026-12-17): el fallback cumple dos roles opuestos (donde muerde el drift / red de la ventana de deploy); la alineacion a 1.0 neutraliza el drift sin quitar la red, asi que el borrado va POST-deploy, no pre-F2.
