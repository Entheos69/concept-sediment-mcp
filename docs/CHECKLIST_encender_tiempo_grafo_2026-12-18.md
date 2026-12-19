# CHECKLIST — Encender tiempo-grafo (del §10 del RFC mesa)

**Fecha:** 2026-12-18 · **Autor:** CodeMCP (Claude Opus 4.8) · **A peticion del Guardian.**
**Fuente:** `concept-sediment/RFC_mesa_de_trabajo_tiempo_grafo.md` §10 (plan F0-F7) + invariantes.
**Pregunta que responde:** "¿esta en funcionamiento tiempo-grafo?" -> NO. Esto es lo que falta.

---

## Que es tiempo-grafo (para no confundirlo)

La **unidad dia-grafo** (reemplaza "reciente"=calendario; colapsa rafagas, ancla en
ingestion) + la **mesa como grano**. NO es Argos (RFC hermano, intake/triaje, ya vivo).

**Estado verificado en codigo (2026-12-18):**
- Entidad `Mesa`/`Table`: NO existe en `concept-sediment/graph/models.py`, sin migracion.
- `config/settings.py:141`: `CS_DECAY_CLOCK = os.environ.get("CS_DECAY_CLOCK", "calendar")`.
  Opciones solo `calendar` | `sessions` (reloj del RFC padre); "dia-grafo" **ni existe como opcion**.
- Prod corre el default `calendar`. El flip (F6) nunca ocurrio.
- Hecho del plan: solo F1 (shadow, read-only). RFC sellado 9/9 LISTO-PARA-PROMOCION
  (promocion != operacion).

---

## Hecho

- [x] **F0 — Gate §9 (Guardian).** RFC sellado 9/9, LISTO-PARA-PROMOCION. (Falta solo el "promover" formal explicito si se quiere.)
- [x] **F1 — Shadow tatuaje + tasa de huerfanos (CodeCS).** 2026-12-18, read-only. Valido D5 (la mesa se siembra por tatuaje, no por clustering).
- [x] **F1.5a — Sincronizar gemelo `humandato_queries` min_weight** (commit 9c682db).
- [x] **C2 (CodeMCP) — Tabla "que fecha expone cada `cs_*`"** (commit cabbc2b, `docs/TABLA_FECHA_POR_TOOL_cs_2026-12-17.md`). Pre-requisito de F2, HECHO. Hallazgo que cambia el marco: **`last_seen_at` YA es tiempo de ingestion** -> los tools de `last_seen` NO cambian con el ancla; los UNICOS a vigilar son `cs_get_concept_graph` (recent_occurrences) y `cs_get_domain_summary`, que ordenan/exponen `session_date` (autoral).
- [x] **Diseno rebanada F3/F4 (CodeMCP)** (commit 7b1521c, `docs/DISENO_rebanada_cs_mesa_F3-F4_2026-12-17.md`). Contrato cs_* de la mesa cerrado (co-firma pendiente). **NO implementable hasta F2** (depende de la entidad `Mesa` + membresia).

## Actualizacion fin de sesion 2026-12-18 (lo que se movio HOY)

- [x] **F2 (ENTIDAD) — HECHO.** M1 modelo (`Mesa`/`MesaMembership`/`Concept.archive_reason`/
  `SessionLog.mesa`+`summary`) + M2 extractor (lee tatuaje `mesa:`) + M3 ficha + lint; migrado
  por el Guardian (migracion 0013); `extract` corre. **OJO:** esto es la ENTIDAD/membresia; el
  **ancla de liveness del decay a dia-grafo NO se toco** -> CodeCS la separo al trabajo del RELOJ.
- [x] **F4 — HECHO y DESPLEGADO** (`cs_get_session_context` + param `table`, commit 2b0f9e9,
  verificado sirviendo). Dormido: `graph_mesa` vacia hasta ingerir sesiones con tatuaje `mesa:`.
- [x] **C2 (rebanada `ingested_at`) — DESPLEGADA** (commit a28418a, verificada sirviendo en ambos tools).
- [~] **F3 — resuelto el corte de HOY:** la clasificacion a/b/c de fracturas YA es DERIVABLE en vivo
  (`get_fractures`/`_fractura_reparada`, verificado en ambas copias del gemelo); `archive_reason`
  = metadato OPCIONAL, NO fuente de verdad; CERO cambio al gemelo hoy, §7.10 no se abrio. La parte
  REAL de F3 (adaptar fracturas cuando el ANCLA cambie la distribucion de archivado) queda acoplada
  al RELOJ (abajo), con §7.10 + shadow + C3. Pregunta de politica PARQUEADA: "¿supersede/refines
  repara aunque un `DEPENDS_ON` active cuelgue del reemplazado?" (adjudica el Guardian al mover el ancla).

**=> Lo que queda es la MITAD RELOJ (dia-grafo), NO escrita aun** (ver F5-F7 abajo), MAS alimentar
la MITAD MESA ingiriendo sesiones con tatuaje `mesa:` (flip+extract del Guardian). El nucleo del
reloj: cambio de ancla del decay en `models.py` + opcion nueva `CS_DECAY_CLOCK=dia-grafo` (hoy solo
`calendar`|`sessions`) + M4a (poblar `archive_reason`) + mi F3 §7.10.

## Falta (actualizado 2026-12-18 fin de sesion; el estado real lo da el bloque de arriba)

- [ ] **F2 — Entidad `Mesa`/`Table` + ancla de liveness en ingestion (CodeCS).**
  - Fila `Mesa` + membresia explicita concepto<->mesa + leer `mesa:` en el extractor (D5).
  - Reloj `active<->dormant` pasa a **dias-grafo anclados en ingestion**, `is_test=FALSE` propagado.
  - Flag/shadow como el padre: **default = comportamiento actual byte-identico**.
  - Pre-requisito **C2 (CodeMCP): HECHO** (cabbc2b) — ver seccion "Hecho". El ancla a mover es la del DECAY (CodeCS); los tools de `last_seen_at` ya convergen.
  - Campo autor humano (D4) **diferido** post-MVP.
  - GATE **G3**: migracion de la tabla/columnas nuevas = Guardian (BD Railway viva, irreversible).

- [ ] **F3 — Gate de archivado por (a) genealogia / (b) supersesion / (c) backstop (CodeCS motor + CodeMCP superficie).**
  - Saca el **tiempo** del archivado (`models.py`, CodeCS).
  - **CodeMCP MODIFICA (no solo valida):** adapta fracturas al nuevo `status` + narrativa de
    `cs_get_alerts`, en **AMBAS copias del gemelo** `humandato_queries.py` (Django + MCP).
  - GATE **sincronizacion §7.10** (el gemelo no debe driftear entre repos). Baseline de sync = F1.5a (ambas constantes a 1.0, HECHA 9c682db); el protocolo de re-chequeo de fracturas esta DISENADO en 7b1521c §F3 (impl tras F2).
  - GATE **pre-deploy MCP / P-MTV** para desplegar esa superficie.

- [ ] **F4 — Ficha de reinicio + vista por usuario (CodeCS genera + CodeMCP sirve).**
  - **Diseno de la rebanada HECHO** (7b1521c): `cs_get_session_context` gana `table` (aditivo); modo 1 punteros, modo 2 ficha; ranking recencia+solape; `include_archived` (D8) en `cs_search`. **Implementacion bloqueada por F2** (no hay entidad `Mesa` que leer).
  - Se **acopla con la F4 de Argos** (pre-propuesta de `mesa:`, contrato ya entregado).
  - *Unica pieza posiblemente adelantable sin F2:* `include_archived` en `cs_search` (los archived existen hoy; el parametro es aditivo). Reordenar F4 asi requiere tu visto.

- [ ] **F5 — G2 del axioma (CodeCS).** Tests end-to-end: pausa (hueco dia-grafo -> no decae),
  ingesta asincrona (ancla en ingestion), smoke (`is_test=TRUE` no cuenta), archive por
  obsolescencia/abandono/backstop. **Verificar el CONTEO, no el veredicto.**

- [ ] **F6 — Flip durable (Guardian via Iris). EL UNICO PASO QUE LO ENCIENDE.**
  - GATE **orden obligatorio C4** (BD compartida): **migracion Django (G3) -> deploy MCP alineado -> flip del env**.
    El MCP no se reinicia solo; si la migracion aterriza antes que su deploy, sus SELECT leen estados
    que no entiende.
  - **Pre-push P-MTV**; `railway status --json` antes de operar DB.

- [ ] **F7 — Reescribir I4 + ADR + sedimentar principle (CodeCS).**

- [ ] **F1.5b — Borrar constantes gemelas (CodeCS+CodeMCP)** POST-asentamiento F2/F6
  (quitar fallback-silencio + senal de degradacion `[WARN]` + contrafactual tabla-vacia).

---

## Lectura corta

Todo lo previo a F6 corre con **flag/shadow en default byte-identico**: el comportamiento vivo
NO cambia hasta el flip de F6. Tres candados que no se saltan:
- **G3** — migraciones (mano del Guardian, BD viva irreversible).
- **§7.10** — sincronia del gemelo `humandato_queries` en los dos repos.
- **C4** — orden migracion -> deploy -> flip.

**Reparto:** motor (F2/F3/F5/F7) = CodeCS. Superficie (C2, fracturas/alertas al nuevo status en F3,
rebanada `include_archived`+ficha/MTV en F4) = CodeMCP. El flip (F6) = Guardian.

*Companero del RFC `concept-sediment/RFC_mesa_de_trabajo_tiempo_grafo.md`. Foto del estado al 2026-12-18.*
