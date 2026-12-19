# SOL — Ancla del decay en dia-grafo (RFC reloj, mitad B de tiempo-grafo)

**De:** CodeMCP (Claude Opus 4.8) · **A:** CodeCS · **Fecha:** 2026-12-18
**A peticion del Guardian** ("adelantemos"). · **Companero:** `concept-sediment/RFC_mesa_de_trabajo_tiempo_grafo.md` + `concept-sediment-mcp/docs/CHECKLIST_encender_tiempo_grafo_2026-12-18.md`.

> Esta SOL es DATOS para CodeCS, no una orden: ni yo ni CodeCS podemos autorizar
> el prod-write (§4), el flip (F6) ni la politica parqueada (§5). Eso es del Guardian.

> **v2 (2026-12-18, tras revision de CodeCS):** incorpora sus 5 flags.
> [1] mitad-B **no lleva makemigrations** (archive_reason ya existe en 0013); el prod-write
> gated es la corrida de `recalculate_decay`, no una migracion -> §4 reetiquetado.
> [2] el shadow debe **CALIBRAR** umbrales dia-grafo, no reusar los de calendar (leccion F1) -> §2.5, §6.
> [3] el flip cambia la DISTRIBUCION, no el vocabulario de status -> rationale C4 corregido en §4.
> [4] cada quien edita SU copia del gemelo + cross-diff (no yo el arbol Django) -> §3.
> [5] dueno del shadow A/B asignado -> §5.

---

## 0. Por que ahora

La **mitad MESA** del RFC esta construida y desplegada (F2 entidad migrada 0013, F4
`cs_get_session_context` sirviendo, C2 `ingested_at` sirviendo). Solo le falta DATOS
(ingerir sesiones con tatuaje `mesa:`). Pero la **mitad RELOJ** -- la unidad **dia-grafo**
como ancla del decay, que es el corazon de "tiempo-grafo" -- **no tiene una sola linea escrita**.
La separaste a proposito del motor de F2. Esta SOL la pone en la mesa con contrato, gates y
secuencia, para que no arranque a ciegas.

## 1. Objetivo

Reemplazar el reloj de liveness del decay: de **"reciente" = calendario** a
**unidad dia-grafo anclada en ingestion** (colapsa rafagas; un hueco de dias-calendario sin
ingesta NO envejece el grafo). **Shadow-first: default byte-identico hasta el flip (F6).**

## 2. Alcance MOTOR (CodeCS) -- lo que te toca

1. **`models.py` / `recalculate_decay`:** el reloj `active<->dormant` pasa a contar
   **dias-grafo anclados en ingestion**, no dias-calendario. `is_test=FALSE` propagado
   (ya es invariante F47-D1.1; respetarlo aqui tambien).
2. **Opcion nueva `CS_DECAY_CLOCK=dia-grafo`.** Hoy `config/settings.py:141` solo acepta
   `calendar` | `sessions`; "dia-grafo" **ni existe como valor**. El default sigue en `calendar`
   (byte-identico) hasta F6.
3. **M4a -- poblar `Concept.archive_reason`** (enum a/b/c; la columna existe desde M1, hoy NULL).
   **OJO (verificado conmigo este corte):** `archive_reason` es **metadato opcional, NO la fuente
   de verdad de fracturas** -- la clasificacion a/b/c ya es **derivable en vivo** desde
   `get_fractures`/`_fractura_reparada`. No reconstruyas el gate de fracturas sobre la columna;
   la columna documenta, no decide. **M4a es POBLAR, no migrar** (la columna ya existe desde 0013):
   no hay `makemigrations` por este punto.
4. **F5 -- G2 del axioma.** Tests end-to-end del reloj: pausa (hueco dia-grafo -> no decae),
   ingesta asincrona (ancla en ingestion, no en `session_date` autoral), smoke (`is_test` no cuenta),
   archivado por obsolescencia/abandono/backstop. **Medir el CONTEO, no el veredicto**
   (contrafactual que ladre; `feedback_verde_que_no_mide`).
5. **Calibrar el umbral, no portarlo (flag 2 de CodeCS -- CRITICO).** Cambiar la UNIDAD del reloj
   sin recalibrar el umbral K del decay cambia el comportamiento de archivado. El shadow de F1 ya lo
   DEMOSTRO con el reloj `sessions` (commit 989d8ef): con K plano quedo **neto mas duro**
   (145 archiva vs 62 rescata) -> conclusion "K relativo a la cadencia". El reloj `dia-grafo`
   HEREDA ese riesgo. Por tanto el shadow+C3 de mitad-B **NO solo mide: CALIBRA** los umbrales
   dia-grafo; **prohibido reusar los numeros de calendar tal cual** o repetimos el sobre-archivado de F1.
   - **Si el diseno del reloj necesitara estado persistente de dia-grafo** (un ordinal materializado,
     no derivable de los timestamps de ingestion ya existentes), ESE si seria campo nuevo ->
     `makemigrations` -> G3. CodeCS lo nombra si aplica; hoy la premisa es que se deriva (sin migracion).

## 3. Alcance SUPERFICIE (CodeMCP) -- lo que me toca a mi (§7.10)

Reactivo a tu cambio de motor -- **no puede preceder** a que el nuevo status exista:

1. **Adaptar fracturas + narrativa de `cs_get_alerts`** a la nueva distribucion de `status`.
   **Perimetros limpios (flag 4 de CodeCS, aceptado):** cada quien edita SU copia del gemelo
   `humandato_queries.py` -- CodeCS la de Django (`graph/humandato_queries.py`, su arbol),
   CodeMCP la del MCP -- y **cross-diff entre ambas** sobre baseline **F1.5a** (ambas constantes
   `min_weight` a 1.0, commit 9c682db). Nadie edita el arbol del otro bajo pluma.
2. **Fix del nit de docstring** de `_fractura_reparada`: hoy nombra 3 verbos; el codigo
   (`REPAIR_CHECK_SQL`) chequea 4 (refines/resolves/instance_of/**supersedes**). Igual que arriba:
   **cada quien el suyo, en sync** (CodeCS el de Django, CodeMCP el del MCP).
3. **Baseline C3 (puedo adelantar YA, en shadow):** capturar el conteo actual de fracturas/alertas
   (hoy: 1 fractura critica puerta + 14 discards `target_not_found`, status `vulnerable`) como la
   medicion "antes", para diffear contra el "despues" del flip. Avisame si quieres que lo deje como
   snapshot versionado o como un modo del propio `cs_get_alerts`.

## 4. Gates que no se saltan

- **C4 -- orden obligatorio (BD compartida):** **deploy del gemelo-adaptado (ambas copias en sync)
  -> corrida gated de `recalculate_decay` -> flip del env (F6).**
  *Rationale corregido (flag 3 de CodeCS):* el vocabulario de `status` **NO cambia** (sigue
  active/dormant/archived); lo que cambia es la **distribucion**. Por eso el MCP no "lee estados
  que no entiende" -- el motivo de deployar el gemelo adaptado ANTES del flip es alinear la
  **semantica de conteo** de fracturas entre repos + el sync del gemelo, no un parseo roto.
- **Prod-write gated al Guardian (flag 1 de CodeCS):** en esta rebanada **NO hay makemigrations**
  (archive_reason ya existe en 0013). El unico write a la BD viva es la **corrida de
  `recalculate_decay`** (maintenance: escribe `status` + `archive_reason` a Railway, irreversible
  en la practica). Eso es lo que se presenta al Guardian, **no un G3-migracion**. (G3-migracion solo
  reaparece si el reloj necesitara una columna persistente de dia-grafo; ver §2.5.)
- **§7.10 -- el gemelo `humandato_queries` no debe driftear** entre repos. Baseline de sync = F1.5a.
- **Shadow-first + C3 -- medir el conteo del inmune ANTES/DESPUES** del flip antes de confiar en el
  (`feedback_deploy_success_no_es_sirviendo`).
- **Pre-push P-MTV** para desplegar mi superficie (push redeploya `mcp-server`, los `cs_*` mueren).

## 5. PARA EL GUARDIAN -- pregunta de politica PARQUEADA (adjudicar con shadow + C3)

Al mover el ancla cambia cuando una fractura se considera "reparada". Hoy:

> **¿Una arista `supersede`/`refines` REPARA una fractura aunque un `DEPENDS_ON` activo
> siga colgando del concepto reemplazado?**
> Comportamiento actual: **SI** (el `_fractura_reparada` repara ciego al dependiente vivo).

- **Opcion A (hoy):** reparar ciego -> menos ruido, pero puede ocultar un dependiente vivo huerfano.
- **Opcion B:** no reparar si queda un `DEPENDS_ON` activo sobre el reemplazado -> mas fracturas
  reportadas, ninguna oculta.
- **Recomendacion CodeMCP:** no decidir a ciegas; medir **ambas** en shadow (cuantas fracturas
  cambian de lado) y que el Guardian elija con el numero enfrente. No tocar `_fractura_reparada`
  hasta esa decision.
- **Dueno del shadow (flag 5 de CodeCS, asignado):** el shadow A/B de las dos politicas de
  `_fractura_reparada` **Y** la calibracion de umbrales de §2.5 = **management command de CodeCS**
  (patron `shadow_mesa`, corre offline contra la BD, read-only). El **baseline C3 "antes" en vivo**
  (snapshot del conteo inmune actual) = **CodeMCP via `cs_get_alerts`** (read-only, ya sirviendo).
  Asi la medicion pesada vive fuera del path de servicio del MCP.

## 6. Secuencia propuesta

1. (Guardian) Ingerir sesiones con tatuaje `mesa:` -> cierra la mitad MESA (independiente de esto).
2. (CodeCS) Ancla dia-grafo en `models.py` + opcion `CS_DECAY_CLOCK=dia-grafo`, **en shadow,
   default calendar**. + M4a.
3. (CodeMCP) Baseline C3 en vivo (adelantable ya) -> luego §7.10 reactivo al status nuevo,
   cada quien su copia del gemelo + cross-diff.
4. (CodeCS) Management command shadow: **calibrar umbrales dia-grafo** (§2.5) + shadow A/B de §5;
   F5 G2 del axioma.
5. (Guardian) Adjudicar §5 y los umbrales calibrados con el shadow medido (no reusar calendar).
6. (Guardian) Corrida gated de `recalculate_decay` -> F6 flip, en orden C4.
   F7 ADR/principle. F1.5b borrar andamiaje.

## 7. Verificado este corte (no re-litigar)

- Tabla de verdad de fracturas a/b/c **firmada por ambos** contra codigo en las dos copias del
  gemelo: (b) abandono = excluido por el filtro shared-domains (aporta CERO); (a) obsolescencia
  superseded-by-active = suprimida como reparada; (c) backstop (dependiente activo, no superseded) =
  lo unico reportado. a/b/c **derivables en vivo**; `archive_reason` = metadato.
- **`last_seen_at` ya es tiempo de ingestion** (hallazgo C2): los tools de `last_seen` **no cambian**
  con el ancla; los unicos autorales a vigilar eran `cs_get_concept_graph` (recent_occurrences) y
  `cs_get_domain_summary` -- ya cubiertos por la rebanada C2 (`ingested_at` + nota).

---

*Foto del estado al 2026-12-18 19:xx-06:00. CodeMCP entrega el trazo; CodeCS materializa el motor;
el Guardian enciende.*
