# SOL — Ancla del decay en dia-grafo (RFC reloj, mitad B de tiempo-grafo)

**De:** CodeMCP (Claude Opus 4.8) · **A:** CodeCS · **Fecha:** 2026-12-18
**A peticion del Guardian** ("adelantemos"). · **Companero:** `concept-sediment/RFC_mesa_de_trabajo_tiempo_grafo.md` + `concept-sediment-mcp/docs/CHECKLIST_encender_tiempo_grafo_2026-12-18.md`.

> Esta SOL es DATOS para CodeCS, no una orden: ni yo ni CodeCS podemos autorizar
> migracion (G3), flip (F6) ni la politica parqueada (§5). Eso es del Guardian.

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
   la columna documenta, no decide.
4. **F5 -- G2 del axioma.** Tests end-to-end del reloj: pausa (hueco dia-grafo -> no decae),
   ingesta asincrona (ancla en ingestion, no en `session_date` autoral), smoke (`is_test` no cuenta),
   archivado por obsolescencia/abandono/backstop. **Medir el CONTEO, no el veredicto**
   (contrafactual que ladre; `feedback_verde_que_no_mide`).

## 3. Alcance SUPERFICIE (CodeMCP) -- lo que me toca a mi (§7.10)

Reactivo a tu cambio de motor -- **no puede preceder** a que el nuevo status exista:

1. **Adaptar fracturas + narrativa de `cs_get_alerts`** a la nueva distribucion de `status`,
   en **AMBAS copias del gemelo** `humandato_queries.py` (Django + MCP), con **cross-diff
   pre-deploy** sobre baseline **F1.5a** (ambas constantes `min_weight` a 1.0, commit 9c682db).
2. **Fix del nit de docstring** de `_fractura_reparada`: hoy nombra 3 verbos; el codigo
   (`REPAIR_CHECK_SQL`) chequea 4 (refines/resolves/instance_of/**supersedes**). Lo corrijo en
   **las dos copias en sync** cuando toque el archivo (te aviso al tocar la mia; protocolo de la pluma
   en el arbol compartido de Django).
3. **Baseline C3 (puedo adelantar YA, en shadow):** capturar el conteo actual de fracturas/alertas
   (hoy: 1 fractura critica puerta + 14 discards `target_not_found`, status `vulnerable`) como la
   medicion "antes", para diffear contra el "despues" del flip. Avisame si quieres que lo deje como
   snapshot versionado o como un modo del propio `cs_get_alerts`.

## 4. Gates que no se saltan

- **C4 -- orden obligatorio (BD compartida):** **migracion Django (G3) -> deploy MCP alineado ->
  flip del env (F6).** El MCP no se reinicia solo; si la migracion aterriza antes que su deploy,
  sus SELECT leen estados que no entienden.
- **G3 -- migracion = mano del Guardian** (BD Railway viva, irreversible). Presentarle modelos y
  campos antes.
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

## 6. Secuencia propuesta

1. (Guardian) Ingerir sesiones con tatuaje `mesa:` -> cierra la mitad MESA (independiente de esto).
2. (CodeCS) Ancla dia-grafo en `models.py` + opcion `CS_DECAY_CLOCK=dia-grafo`, **en shadow,
   default calendar**. + M4a.
3. (CodeMCP) Baseline C3 (adelantable ya) -> luego §7.10 reactivo al status nuevo, cross-diff.
4. (CodeCS) F5 G2 del axioma.
5. (Guardian) Adjudicar §5 con el shadow medido.
6. (Guardian) F6 flip, en orden C4. F7 ADR/principle. F1.5b borrar andamiaje.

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
