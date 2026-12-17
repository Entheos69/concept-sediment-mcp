# Que fecha expone cada tool `cs_*` (entregable C2 / F2 del RFC mesa)

**Fecha:** 2026-12-17
**Autor:** CodeMCP
**Para:** F2 del `RFC_mesa_de_trabajo_tiempo_grafo.md` — "antes de tocar el ancla de liveness, declarar campo por campo que fecha expone cada `cs_*`, para no mover el bug `last_seen`-vs-decay de lugar" (C2).
**Metodo:** leido en `queries.py`, `humandato_queries.py`, `discard_queries.py`, `server.py` (no de memoria). Verificado contra el grafo vivo.

---

## Hallazgo que cambia el marco

**`last_seen_at` YA es tiempo de INGESTION, no fecha autoral.** `Concept.add_occurrence` hace `self.last_seen_at = timezone.now()` (`graph/models.py:543`) en el momento en que el extractor procesa el YAML. La divergencia que el RFC §0 describe NO esta entre los tools y el decay: esta entre:

- **`last_seen_at`** (lo que exponen los tools) = **ingestion** (p.ej. 2026-12-11, el `pulled_at`).
- **`last_mention_date`** (lo que usa el decay calendario, derivado del `session_id`) = **autoral** (p.ej. 2026-12-01).

**Implicacion directa para F2:** el ancla de liveness que el RFC quiere mover a ingestion es la del DECAY (lado CodeCS, `models.py`). Los tools que exponen `last_seen_at` **YA estan del lado ingestion** — convergen con el decay DESPUES del fix, no antes. **No requieren cambio.** Lo que hay que vigilar son los dos tools que exponen/ordenan por `session_date` (autoral).

---

## Tabla

| Tool | Fecha(s) que EXPONE | Orden | Semantica de la fecha | ¿Cambia con el ancla (F2)? |
|---|---|---|---|---|
| `cs_search_concepts` (embedding) | `last_seen` ← `last_seen_at` | similitud embedding | **ingestion** | No — ya es ingestion |
| `cs_search_concepts` (fallback texto) | `last_seen` ← `last_seen_at` | `weight DESC` | **ingestion** | No |
| `cs_get_active_concepts` | `last_seen` ← `last_seen_at` | `weight DESC` | **ingestion** | No |
| `cs_get_session_context` | **NINGUNA** (`last_seen_at` se SELECT pero NO se expone ni ordena) | `type`→`weight DESC` | — | No — insensible al ancla salvo via `status='active'` |
| `cs_get_concept_graph` | concepto: `last_seen` ← `last_seen_at` (ingestion); **ocurrencias: `date` ← `session_date` (autoral), orden `session_date DESC`** | relaciones por `strength`; ocurrencias por `session_date` | **MIXTO** | **SI vigilar** — las ocurrencias ordenan/exponen fecha AUTORAL |
| `cs_get_domain_summary` | actividad reciente: `date` ← `session_date` (autoral), orden `session_date DESC` | `type`/`status`, `weight`; sesiones por `session_date` | **autoral** | **SI vigilar** |
| `cs_get_alerts` (fracturas) | `last_seen` ← `last_seen_at` | — | **ingestion** | No |
| `cs_session_open` | compone search (`last_seen_at`) + alerts (`last_seen_at`) | similitud | **ingestion** | No |
| `cs_audit_thread` | compone `search_by_text` (`last_seen_at`) + `get_concept_with_relations` (ocurrencias `session_date`) | — | **MIXTO** | SI vigilar (via `get_concept_with_relations`) |
| `cs_get_discards` | `discarded_at` | `discarded_at` | tiempo del evento de descarte (≈ ingestion del discard), NO liveness de concepto | No |
| `cs_record_measurement` (W) | registra su propia fecha de medicion | — | evento de medicion | No |
| `cs_get_audit_log` | `timestamp` | `timestamp DESC` | evento de auditoria, NO liveness | No |

---

## Correcciones que esta tabla hace al RFC (nota para F2, NO reabre el gate)

1. **§5 dice que `cs_get_session_context` rankea por "weight + last_seen".** Inexacto: rankea por `type` (principle→pattern→event) y luego `weight DESC`, y **no expone `last_seen` en absoluto** (el `last_seen_at` del SELECT queda sin usar). Es insensible al cambio de ancla salvo por `status='active'`. (`queries.py:749-755`, salidas JSON `:785-793` y Markdown `:824-851`.)
2. **El supuesto implicito de que los tools exponen fecha autoral y hay que "moverlos" a ingestion es falso:** `last_seen_at` ya es ingestion. Los tools de `last_seen` no cambian; convergen con el decay tras el fix.

## Recomendacion para F2 (decision de CodeCS + CodeMCP)

El unico riesgo real tras mover el ancla del decay a ingestion: **`cs_get_concept_graph` (recent_occurrences) y `cs_get_domain_summary` ordenan/exponen `session_date` (autoral).** Un agente puede leer "ocurrencias recientes" como "recientemente vivo", y para un concepto de ingesta asincrona eso vuelve a divergir (el bug de §0, movido de lugar).

- **Opcion conservadora (recomendada):** conservar `session_date` para el ORDEN (el RFC dice "autoral se conserva para genealogia y orden") pero **etiquetar el campo** como `session_date`/autoral en la salida, y — si F2 agrega una columna de ingestion a `ConceptOccurrence` — exponer ambas (`session_date` + `ingested_at`) para que el lector no confunda orden-genealogico con vigencia.
- **No tocar** los tools de `last_seen_at`: ya estan del lado correcto.

Esto es insumo de F2, de CodeCS (motor/ancla) + CodeMCP (que fecha sirve cada tool). No cambia ninguna decision sellada del gate §9.
