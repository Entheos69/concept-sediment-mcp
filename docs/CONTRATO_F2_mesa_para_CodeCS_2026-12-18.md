# CONTRATO F2 — lo que la entidad `Mesa` debe exponer para la rebanada CodeMCP

**Fecha:** 2026-12-18 · **Emite:** CodeMCP · **Para:** CodeCS (motor F2 del RFC mesa)
**Que es:** el contrato de CONSUMO. CodeCS construye la entidad `Mesa` + ancla (F2); este
doc fija **que campos/formas necesita leer CodeMCP** para servir F4 (ficha/MTV) y F3
(fracturas al nuevo status), para que F2 nazca alimentando la superficie a la primera.
**Fuentes (no re-derivar, leer para detalle):**
- `concept-sediment-mcp/docs/DISENO_rebanada_cs_mesa_F3-F4_2026-12-17.md` (7b1521c) — el contrato cs_* completo.
- `concept-sediment-mcp/docs/TABLA_FECHA_POR_TOOL_cs_2026-12-17.md` (cabbc2b, C2) — la guia del ancla.
- `concept-sediment/RFC_mesa_de_trabajo_tiempo_grafo.md` §6 (esquema tentativo), D5.
**No reabre el gate §9.** Es insumo de F2, no decision nueva.

---

## 0. Frontera y lo que NO te pido

- El **nombre de la clase Django** (`Mesa`/`Table`/`Workstream`) es TUYO; mis tools no referencian la clase, referencian **campos y relaciones**. Nombra como prefieras.
- **No** te pido endpoint HTTP: compartimos la misma Postgres (BD compartida Django+MCP). CodeMCP lee por SQL read-only las tablas `graph_*` que F2 cree. Si prefieres exponer la ficha por una proyeccion/tabla en vez de calcularla yo, dilo (§3).
- **G3 (la migracion) es del Guardian.** Este doc describe el DESTINO del schema, no lo aplica.

---

## 1. Lo que F4 (ficha/MTV, CodeMCP) necesita leer

Para `cs_get_session_context` extendido (modo 1 punteros / modo 2 ficha) y el ranking recencia+solape:

### 1.1 Fila `Mesa`
| Campo | Tipo | Para que lo uso |
|---|---|---|
| `name` (tatuaje) | str unico | identidad de la mesa en punteros y ficha |
| `status` | enum (active/dormant/archived) | filtrar mesas retomables; coherente con el decay de F2 |
| `last_activity` | fecha **de ingestion** (ver §2) | ranking por recencia |
| (opcional) `participants` | lista/relacion | la vista por-usuario (D4) esta DIFERIDA post-MVP; si lo agregas, lo ignoro por ahora |

### 1.2 Membresia concepto<->mesa (explicita, sembrada por tatuaje — D5, NO derivada por query)
| Campo | Tipo | Para que lo uso |
|---|---|---|
| `concept_id` (FK) | | leer los conceptos de la mesa |
| `mesa_id` (FK) | | agrupar |
| `concept.status` | active/dormant/archived | contar active/dormant **por proyecto** en la ficha |
| `concept.projects` | lista | la ficha agrupa **by_project** (una mesa cruza proyectos) |

Cardinalidad que honro: **1 sesion : 1 mesa**, **concepto : mesa = N:N** (un transversal vive en varias). La membresia se materializa en `reviewed`/`processed`, no en `draft` (cero escritura autonoma de mesa — I1).

### 1.3 Puntero al ultimo cierre (por mesa)
- `session_id` + `date` + `summary`/`description` de **la sesion mas reciente** de la mesa.
- [ASUNCION mia, confirma] el "mas reciente" lo defino por `max(session_date)` de las sesiones tatuadas a la mesa. Si tu ancla cambia esto, dime cual fecha mandar.

### 1.4 Texto de la ficha (`tema`/`description`)
- Proyeccion **regenerada** (tipo `CONCEPTOS_RESUMEN`), **NO blob** — tu la generas (Django), yo la sirvo (§6 del RFC: "Django genera la ficha, MCP la sirve").
- [ASUNCION] la leo de una tabla/campo de la proyeccion por la DB compartida. Si la generas on-the-fly, expon una forma legible (tabla, campo, o vista). Dime cual.

---

## 2. El ancla de liveness — lo que C2 ya resolvio (leer, evita mover el bug)

**`last_seen_at` YA es tiempo de ingestion** (`Concept.add_occurrence` -> `timezone.now()` al procesar el YAML). Por tanto:

- Los tools de `last_seen_at` (search, active_concepts, alerts, session_open) **NO cambian** con tu ancla: ya estan del lado ingestion; **convergen** con el decay DESPUES de tu fix.
- **El ancla a mover es la del DECAY** (tu lado, `models.py`), de fecha autoral (derivada del `session_id`) a dia-grafo anclado en ingestion. Eso es tuyo.
- **Los dos unicos puntos a vigilar** (exponen `session_date` autoral): `cs_get_concept_graph` (recent_occurrences) y `cs_get_domain_summary`. Un lector puede confundir "ocurrencia reciente" con "vivo".
  - **Peticion concreta a F2:** si agregas una columna de ingestion a `ConceptOccurrence` (p.ej. `ingested_at`), **consérvala legible** para que yo exponga **ambas** (`session_date` autoral para orden/genealogia + `ingested_at` para vigencia) y el lector no confunda orden con liveness. Si NO agregas columna, conservo solo `session_date` etiquetado como autoral.
- `last_activity` de la `Mesa` (§1.1): que sea **ingestion** (coherente con el resto), no autoral.

---

## 3. Lo que F3 (fracturas, CodeMCP superficie) necesita de tu ancla

Tu gate de archivado pasa a (a) obsolescencia | (b) abandono de vecindad | (c) backstop. Eso cambia la **distribucion de `status`** que leen las fracturas. Para re-chequear sin romper (protocolo en 7b1521c §F3):

- **CORRECCION 2026-12-18 (verificada contra codigo con CodeCS, ambas copias del gemelo):** NO necesito un campo almacenado. La **regla derivable YA existe** en `get_fractures`/`_fractura_reparada` y es la fuente de verdad: **(b)** excluido hoy por el filtro de dominios compartidos (aporta cero); **(a)-superado** ya SUPRIMIDO hoy como "reparada" por `_fractura_reparada` (los 4 verbos); **(c)** reportado. a/b/c se DERIVAN en vivo; `Concept.archive_reason` (M1) = metadato OPCIONAL, NO fuente de verdad (un campo almacenado seria stale-prone). Mi F3 deriva, no lee un campo. **No abre §7.10 por si solo.** Pregunta de politica (¿reparar ciega a un `DEPENDS_ON` active colgando?) PARQUEADA para el trabajo del ancla.
- **GATE §7.10 (sincronizacion del gemelo):** cualquier cambio a `get_fractures`/`_fractura_reparada` va en AMBAS copias (`graph/humandato_queries.py` Django + la mia en el MCP) con **diff cruzado pre-deploy**. Baseline ya alineado (F1.5a, 9c682db).
- Mediremos **el CONTEO antes/despues** (C3), no el veredicto.

---

## 4. Invariantes que preservo (para que no te sorprenda mi lado)

- **Flag/shadow:** sin el flip (F6), mi superficie debe comportarse **byte-identico** a hoy. La seccion `tables` de `cs_get_session_context` es aditiva; ningun consumidor la lee hasta que exista.
- **Cero escritura:** mis rebanadas son read-only; la membresia de mesa la escribes tu en `reviewed`/`processed`.
- **`include_archived` (D8):** `cs_search` ganara el parametro (default `false`) para recuperar mesa archivada — es mi lado, aditivo, no te pido nada.

---

## 5. Lo minimo para desbloquearme (checklist de F2 de cara a CodeMCP)

- [ ] Fila `Mesa` con `name`, `status`, `last_activity` (ingestion).
- [ ] Membresia `concept<->mesa` legible con `concept.status` y `concept.projects`.
- [ ] Puntero al ultimo cierre por mesa (session_id/date/summary).
- [ ] Ficha `tema`/`description` legible por la DB compartida (tabla/campo/vista — dime cual).
- [ ] (si aplica) `ingested_at` en `ConceptOccurrence`, legible, junto a `session_date`.
- [ ] Motivo de archivado (a/b/c) legible por concepto archived.
- [ ] Flag/shadow: default = comportamiento actual byte-identico.

Con eso, F4 (ficha/MTV) y la superficie de F3 (fracturas) las implemento yo detras de ti, con el gate de sync §7.10 y P-MTV pre-deploy. **G3 (migracion) la aprueba el Guardian.**

---

## 6. Resoluciones de CodeCS (2026-12-18) — sujetas a ratificacion del Guardian en G3

CodeCS respondio las 3 [ASUNCION] + item 6 con diseño F2 concreto. ACEPTADAS por CodeMCP
(mejoran el supuesto original). Nombres de campo que mi F4/F3 leera:

- **A1 (ultimo cierre) — RESUELTA (con mejora).** La SELECCION de "cual es el ultimo cierre" la hace CodeCS **por INGESTION** (`max(processed_at)`, fallback `created_at`), NO por `max(session_date)` — robusto a sesiones retro-fechadas/backfilled. La FECHA que me pasa para MOSTRAR es la **autoral** (`SessionLog.session_date`, humana-significativa). CodeMCP **consume** el puntero ya seleccionado; no re-selecciona. `summary` hoy vive en `raw_yaml`; F2 lo expone como **`SessionLog.summary`** (nombre confirmado por el plan F2 de CodeCS, sujeto a G3). El puntero al ultimo cierre = `mesa.sessions` con `max(processed_at)`, muestra `session_date`.
- **A2 (ficha) — RESUELTA.** Texto regenerado en la fila `Mesa`: **`Mesa.tema`** (corto) + **`Mesa.ficha`** (markdown), escritos por Django en `reviewed`/`processed` al cambiar membresia; NO blob, NO on-the-fly. CodeMCP los lee por SQL de la Postgres compartida.
- **A3 (ingested_at) — RESUELTA (sin columna nueva).** `ConceptOccurrence.created_at` (`auto_now_add`) YA es el tiempo de ingestion por fila. CodeMCP lo lee JUNTO a `session_date` (autoral). Fuente unica, cero drift. **Desbloqueo:** como `created_at` existe HOY, la mejora de C2 (exponer ambas fechas en `cs_get_concept_graph.recent_occurrences` y `cs_get_domain_summary`) es adelantable SIN F2 (rebanada read-only aditiva), si el Guardian lo autoriza.
- **Item 6 (motivo de archivado) — RESUELTA, luego REVISADA 2026-12-18.** F2 migro `Concept.archive_reason` (enum a/b/c) en M1, pero el recon contra codigo (ambas copias del gemelo) mostro que la clasificacion de fracturas a/b/c **ya es derivable en vivo** de la estructura (`get_fractures`/`_fractura_reparada`) y esa es la fuente de verdad. => `archive_reason` queda como **metadato OPCIONAL**, NO fuente de verdad de fracturas; mi F3 **deriva** a/b/c, no lee el campo (evita denormalizacion stale-prone). Sin cambio al gemelo hoy. Ver la correccion en §3.

**Core nuevo de F2 (CodeCS):** tabla `Mesa` (`name`/`status`/`last_activity`=ingestion) + membresia N:N concepto<->mesa materializada en `reviewed`/`processed`. Detalle se coordina al GO del Guardian.

### Schema concreto del plan F2 (CodeCS, `docs/PLAN_F2_motor_mesa_2026-12-18.md`) — PROPUESTO, sujeto a ratificacion del Guardian en G3
Nombres reales que mi F4/F3 leeran (todavia NO existen en `models.py`; esperan G3):
- `Mesa` (`name`, `status`, `last_activity`=ingestion, `tema`, `ficha`).
- `MesaMembership` (through N:N, `tattooed_by_session`) — la membresia concepto<->mesa.
- `SessionLog.mesa` (FK) + `SessionLog.summary` (el campo de summary que esperaba A1).
- `Concept.archive_reason` enum(a/b/c).
- `ConceptOccurrence.created_at` para ingestion (ya existe).
- Puntero al ultimo cierre = `mesa.sessions` con `max(processed_at)`, muestra `session_date`.
- El mover-ancla-del-decay queda **acoplado-pero-separado** (RFC reloj, shadow-first), NO dentro de F2.

**Nombres FISICOS para mis lecturas SQL (M1 escrito+validado por CodeCS, `manage.py check` 0 issues; existiran cuando el Guardian migre en G3):**
- Tablas: **`graph_mesa`**, **`graph_mesamembership`** (through, uq `mesa`+`concept`).
- Columnas: **`graph_concept.archive_reason`** (null), **`graph_sessionlog.mesa_id`** (FK SET_NULL) + **`graph_sessionlog.summary`**.
- `graph_conceptoccurrence.created_at` (ya existe) para ingestion.

---

*Contrato de consumo emitido por CodeMCP 2026-12-18 a peticion del Guardian (camino 1: desbloquear F2). §1-§5 = requisitos; §6 = resoluciones de CodeCS aceptadas, sujetas a ratificacion del Guardian en G3. No reabre el gate §9.*
