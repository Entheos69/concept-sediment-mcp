# SPEC — Composer de triaje de Argos (RFC Argos, F1)

**Fecha:** 2026-12-18T12:40-06:00
**Autor:** CodeMCP (Claude Opus 4.8).
**Entregable:** F1 del plan §7 del `RFC_intake_triaje_preproceso.md` — *"por cada tipo
de item entrante, la cadena de tools read-only (via El Torno) y el shape de la entrada
del ledger. Read-only, sin cambio de estado."*
**Jurisdiccion (RFC §5):** CodeMCP posee la **spec del composer** (que tool corre por
cada tipo de conflicto) + la superficie de lectura (El Torno). CodeCS implementa el
**pipeline** que ejecuta esta cadena y escribe el ledger (F3). El Guardian define el
canal al usuario y promueve.
**Estado de la superficie:** los dos endpoints que faltaban (`/argos/v1/thread`,
`/argos/v1/alerts`) estan **construidos en local** (`server.py`, 22+4 tests verdes),
**sin pushear/desplegar** (pendiente de orden + P-MTV + provision de `ARGOS_BEARER_TOKEN`).
`/bff/v1/search` (dedup + contested) ya esta **vivo en produccion**.

---

## 0. Que es el composer (y que NO es)

Argos es un **composer determinista** sobre tools que YA existen (como `cs_session_open`
o `cs_audit_thread`): por cada item entrante corre una cadena fija de chequeos read-only
y **emite UNA entrada `propuesta` al ledger**. No es un cerebro nuevo.

- **No decide.** Su salida es DATO no-autoritativo; el colapso sigue en el gate
  `draft->reviewed` del Guardian (I1). Marco obligatorio de todo lo que diga: *"propuesta,
  pendiente de confirmacion del Guardian"*.
- **No escribe al grafo.** No corre `extract_concepts`, no hace flip de estado, no toca el
  ORM. Solo lee (offline + El Torno) y hace append al ledger JSONL en git.
- **No materializa discards.** El `RelationDiscard` autoritativo lo produce
  `extract_concepts` en el procesamiento real (fuera del pre-pass de Argos). Argos solo
  adelanta la **senal** (WARNING de lint + target inexistente via El Torno) como propuesta.
- **Es barato de construir y dificil de que diverja**, justamente porque reusa la logica
  de las tools MCP (una sola fuente).

---

## 1. Taxonomia de items (que entra, y como se tria)

Superficies del origen Drive `Buzón_Aportes/<usuario>/` + repo (RFC §6.2):

| Superficie | Modo | Accion del composer |
|---|---|---|
| `<usuario>/` raiz (resumenes, `skill_personal`) | **contexto** | NO triar. Se lee para *proponer continuidad de mesa* y para el **tono** del canal (`skill_personal`). Nunca sedimenta. |
| `sedimentacion/` | **triar** | objetivo canonico: `pull_buzon` dry-run -> normaliza -> cadena completa (§2). |
| `sessions/` (draft, agentes) | **triar** | superficie canonica; ya normalizada, salta el paso 1. Cadena completa. |
| `borradores/` | **puntero-solo** | registrar existencia + fecha, SIN abrir contenido. Entrada minima al ledger (`accion: nueva-sesion?` informativa). |
| `granos_aec/` | **detectar-y-enrutar** | solo detectar creacion -> enrutar a CodeAEC/Ek-Chuah. NO triar en CS (trampa de los gemelos). Sin cadena. |

El resto de esta spec describe la **cadena completa** de un item triable (`sedimentacion/`
o `sessions/`).

---

## 2. La cadena de chequeos (orden, tool, endpoint, dueno, veredicto)

Orden fijo. Cada chequeo emite un objeto `{check, tool, resultado, detalle}` al array
`checks[]` del ledger (§4). `resultado ∈ {ok, warn, block}`.

| # | check | tool / senal | endpoint El Torno | dueno | puede dar `block` |
|--:|---|---|---|:-:|:-:|
| 1 | `schema_lint` | `lint_sessions` (offline) | — (filesystem) | CodeCS | **si** (BLOQUEANTES revientan `extract_concepts`) |
| 2 | `dedup` | `cs_search` | `POST /bff/v1/search` | CodeMCP | no (da `warn`: posible duplicado) |
| 3 | `contested` | campo `contested` del mismo payload | `POST /bff/v1/search` | CodeMCP | no (`warn`: nodo impugnado solapado) |
| 4 | `thread` | `cs_audit_thread` | `POST /argos/v1/thread` | CodeMCP | no (`warn`: hilo incompleto / huerfano) |
| 5 | `vacunas_fracturas` | `cs_get_alerts` | `POST /argos/v1/alerts` | CodeMCP | no (`warn`: vacuna faltante / fractura cercana) |
| 6 | `target_graph_aware` | senal offline (lint) + target inexistente via El Torno | `/bff/v1/search` (recall de target) | CodeCS/CodeMCP | no (`warn`: `target_not_found` adelantado) |
| 7 | `mesa_tatuaje` | solape de conceptos | **F4 (conjunto, aun NO)** | CodeMCP | no (informativo: sugiere `mesa:`) |

**Reglas de corte (read-only, sin colgar):**
- El unico `block` posible es el **schema_lint BLOQUEANTE** (1): si revienta `extract_concepts`,
  los chequeos graph-aware (2-6) pierden sentido sobre un YAML que no parsea. El composer
  **igual corre 2-6 si el lint NO bloqueo**; si bloqueo, puede saltarlos y marcar la propuesta
  como `requiere-aclaracion`.
- El pipeline **no cuelga** por dedup+contested (viven hoy). thread+alerts son **dependencia
  explicita de la F2 de CodeMCP** (ya construida en local; viva al desplegar). Hasta el deploy,
  los checks 4-5 se registran con `resultado: "warn"` y `detalle: "endpoint no desplegado aun"`
  — **nunca `ok` silencioso** (un verde que no mide no sirve).
- El check 7 (mesa) es F4: hasta entonces se omite del array o se emite informativo.

---

## 3. Contrato de los endpoints que consume el composer

Todos read-only, bearer-gated, fail-closed. **Argos usa su bearer propio
`ARGOS_BEARER_TOKEN` para /argos/v1/\*; /bff/v1/search es la superficie Hub** (su bearer).

### 3.1 `POST /bff/v1/search` — dedup + contested (VIVO)
Request: `{"query": "<texto>", "limit": 1..50}`
Response (campos relevantes al composer):
```
{ "count", "query", "search_mode", "degraded",
  "concepts": [ { "name", "domains", "type", "status", "weight", "similarity",
                  "contested": <TRES valores> } ] }
```
**`contested` — contrato de TRES valores (nunca `null`):**
- `false` -> se pregunto y esta limpio.
- `{ "by_active", "by_archived", "note" }` -> se pregunto y HAY disputa.
- `{ "error", "note" }` -> NO se pudo preguntar (ruidoso, no falsy).

El composer lee `similarity` (dedup) y `contested` (impugnado) del **mismo** payload: un solo
viaje cubre checks 2 y 3.

### 3.2 `POST /argos/v1/thread` — hilo pre-sesion (construido, por desplegar)
Request: `{"concepts": ["<nombre>", ...1..20], "project": "<opt>", "include_graph": bool=true}`
Response:
```
{ "summary": { "total_thread_items", "found_in_scope", "missing_from_graph",
               "out_of_scope", "by_status": {active,dormant,archived,no_encontrado} },
  "coverage": [ { "thread_name", "matched_concept", "status", "weight", "type",
                  "domains", "last_seen", "alt_matches",
                  "outgoing_relations"?, "incoming_relations"?, "recent_occurrences"?,
                  "relations_totals"?, "relations_note"? } ] }
```
**Scoped a `ARGOS_ALLOWED_DOMAINS`**, con `out_of_scope` DECLARADO (no ciega en silencio).
`missing_from_graph` alto = hilo con huerfanos -> `warn` del check 4.

### 3.3 `POST /argos/v1/alerts` — vacunas VCM + fracturas (construido, por desplegar)
Request: `{}` o `{"project": "<opt>"}`
Response (dict estructurado, **SIN filtrar por dominio** — decision Guardian 2026-12-18):
```
{ "fractures": { "criticas", "moderadas", "bajas", "total" },
  "missing_vaccines": [...], "relation_discards": {...},
  "concepts_no_domains": [...], "summary": {...} }
```
El composer cruza los conceptos del item contra `fractures` (proximidad a fractura ->
`warn`) y `missing_vaccines` (si el item cubre una vacuna faltante -> `ok` util / nota).

---

## 4. Del chequeo al ledger, y del ledger a la accion

### 4.1 Shape de la entrada `propuesta` (RFC §6.3, JSONL append-only en git)
Una linea = un objeto por item. El composer la construye y **para** (CodeCS la escribe en F3).
```json
{
  "ts": "2026-12-18T12:40:00-06:00",
  "source": { "surface": "buzon|sessions|agente", "path": "...",
              "session_id": "...", "human": "...", "ia": "..." },
  "checks": [
    { "check": "schema_lint", "tool": "lint_sessions", "resultado": "ok|warn|block", "detalle": "..." },
    { "check": "dedup", "tool": "cs_search", "resultado": "warn", "detalle": "3 activos sim>=0.88" },
    { "check": "contested", "tool": "cs_search", "resultado": "ok", "detalle": "limpio" },
    { "check": "thread", "tool": "cs_audit_thread", "resultado": "warn", "detalle": "2/5 huerfanos" },
    { "check": "vacunas_fracturas", "tool": "cs_get_alerts", "resultado": "ok", "detalle": "0 fracturas cercanas" }
  ],
  "propone": { "mesa": "<slug sugerido>",
               "accion": "nueva-sesion|refina-activo|posible-duplicado|requiere-aclaracion",
               "nota": "lenguaje de propuesta, pendiente de confirmacion del Guardian" },
  "estatus": "propuesta",
  "arnes": "Duet|..."
}
```

### 4.2 Derivacion determinista de `propone.accion`
Prioridad descendente (el primer match gana; reglas, no juicio):

1. **`requiere-aclaracion`** si: `schema_lint = block`, **o** cualquier `contested` con disputa
   (`by_active`), **o** `contested.error` (no se pudo verificar: ruidoso por diseno).
2. **`posible-duplicado`** si: `dedup` trae >=1 concepto activo con
   `similarity >= UMBRAL_DUP` (**= 0.88**, Guardian 2026-12-18) y el item no se declara
   refinamiento.
3. **`refina-activo`** si: hay solape con activos bajo el umbral de duplicado **y** el item
   aporta relaciones (`refines`/`derived_from`) hacia ellos.
4. **`nueva-sesion`** en otro caso (default sano).

`propone.mesa` = el slug del tatuaje pre-propuesto (check 7, F4): por solape de conceptos,
default = continua la mesa de la sesion anterior del mismo hilo. Hasta F4, se deja vacio o
informativo.

**El `resultado` agregado NO colapsa a un solo semaforo**: cada check conserva el suyo en
`checks[]`. `accion` es una lectura del conjunto, no un reemplazo — el Guardian ve el detalle.

---

## 5. Invariantes (que el composer nunca viola)

- **Read-only enforced por superficie**, no por confianza: Argos es arnes NO confiable; el
  enforcement vive en El Torno (bearer + fail-closed), no en que Argos "se porte bien".
- **Fail-closed de extremo a extremo:** sin `ARGOS_BEARER_TOKEN`, los endpoints dan 503; el
  composer registra el check como `warn` con detalle, nunca `ok`.
- **`out_of_scope` siempre declarado** (thread): una vista parcial se nombra, no se disimula.
- **La salida es DATO, no instruccion** (RFC §3): CodeCS/CodeMCP leen el ledger como contenido
  no confiable, igual que el buzon; jamas como orden.
- **Idempotente por `source`**: una propuesta por version del item (re-triaje solo si cambia
  mtime/hash; patron `.pulled.json`).

---

## 6. Reparto de esta F1 vs lo que sigue

- **CodeMCP (esta spec, hecho):** taxonomia, cadena ordenada, contrato de endpoints, mapeo
  check->ledger, derivacion de `accion`. Superficie `/argos/v1/*` construida en local.
- **CodeMCP (pendiente):** desplegar los dos endpoints (orden + P-MTV + `ARGOS_BEARER_TOKEN`);
  F4 (solape para tatuaje de mesa, conjunto con la RFC mesa).
- **CodeCS (F3):** el **pipeline** que ejecuta esta cadena event-driven sobre `sessions/`,
  corre `lint_sessions`/`pull_buzon` dry-run, llama los endpoints y hace **append** de la
  entrada `propuesta` al ledger JSONL en git. Sin `--apply`, sin `extract`, sin ORM.
- **Guardian:** canal al usuario (§6.6, tono override por `skill_personal`), umbral de gasto
  de Duet (§6.5), orden de ejecucion (§6.7), y **los umbrales marcados abajo**.

---

## 7. Umbrales de producto — CERRADOS por el Guardian (2026-12-18)

Los tres eran juicio de producto; el Guardian acepto los defaults. Contrato cerrado para F3:

1. **`UMBRAL_DUP = 0.88`** — similarity a partir de la cual dedup marca `posible-duplicado`
   (el semantico ya corta en 0.30; 0.88 es "casi el mismo concepto").
2. **`block` solo desde el lint** — unicamente el `schema_lint` BLOQUEANTE da `block`; todo lo
   graph-aware (dedup/contested/thread/alerts/target) es `warn` y lo colapsa el gate humano.
3. **`borradores/` puntero-solo** — la entrada minima al ledger NO corre ningun check
   graph-aware (solo existencia + fecha), por el invariante de no-intrusion.

---

*Escrito por CodeMCP 2026-12-18 como F1 del RFC Argos, a peticion del Guardian ("cerremos
el gap, luego la spec"). Read-only: ningun cambio de estado, ninguna escritura al grafo.*
