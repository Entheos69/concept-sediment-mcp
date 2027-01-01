# El Torno del Catastro — diseño v2 (consolidado, fuente única)

- **Arranque de la consolidación:** CodeMCP, por instrucción del Guardián (2026-12-31). **Dueño del diseño:** el Bibliotecario (Cowork). **Co-firma de la cáscara:** CodeMCP. **Con copia a:** CodeCS.
- **Estatus:** Decisiones de diseño **RATIFICADAS** por el Guardián (§0, 2026-12-31). Pendiente solo: co-firma del Bibliotecario y de CodeCS + finalización por el Bibliotecario en `Destilados/`. **Supersede** a: PROPUESTA v1, adenda v1.1, `SOL_CodeMCP…F2`, `RESPUESTA_Cowork…F2`, `RESPUESTA_CodeMCP…cierre_seam`, `RESPUESTA_CodeMCP…ajustes_v2`. Ese es el único propósito: cerrar la dispersión en cinco documentos (riesgo que declaró el Bibliotecario).
- **Regla de este doc:** no inventa nada. Consolida lo ya acordado y marca explícitamente lo que sigue **pendiente de ratificación**. Las secciones de diseño son del Bibliotecario (compiladas aquí); las de interfaz de la cáscara y el mapeo HTTP son de CodeMCP.

---

## 0. Ratificaciones (estado, para que el Guardián cierre las casillas)

| # | Decisión | Estado |
|---|---|---|
| Prefijo | Superficie `/catastro/argos/v1/*` (servicio propio del Catastro) | **RATIFICADO** (Guardián, 2026-12-31) |
| 6 | Primer consumidor = Argos | **DECIDIDO** (Guardián, 2026-12-29) |
| 5 | Ejecutor = B1 (CodeMCP sirve, servicio aparte; Bibliotecario dueño del dato) | **GO del Guardián** (2026-12-31) |
| 1 | Eje = lista de publicación explícita (D) | **RATIFICADO** (Guardián, 2026-12-31) |
| 3 | Membrana: el extracto (`snippet`) tampoco cruza | **RATIFICADO** (Guardián, 2026-12-31) |
| 4 | Transporte de la proyección = dentro del repo del servicio (refinado, §8) | **RATIFICADO** (Guardián, 2026-12-31) |
| 2 | Semilla = los 8 ADR y RFC | **RATIFICADO** (Guardián, 2026-12-31) |
| 7 | `estatus_efectivo` dentro del día 1 (extrayendo la lógica del mirador) | **RATIFICADO** (Guardián, 2026-12-31) |
| 8 | Pedir a CodeCS la especificación del chequeo de Argos (F0.5) | **RATIFICADO** (Guardián, 2026-12-31) → desbloquea el SOL del Bibliotecario a CodeCS |

Todas las decisiones de diseño (§0) quedan **ratificadas** (Guardián, 2026-12-31) y el seam de interfaz cáscara↔paquete (secciones 5–9) está **convergido**. **Arranca F1** (paquete, Bibliotecario); **F2** (cáscara, CodeMCP) sigue detrás de que la mesa aterrice. El SOL F0.5 del Bibliotecario a CodeCS queda desbloqueado.

---

## 1. Qué es (diseño — Bibliotecario)

Compuerta REST de **solo lectura** para que un consumidor remoto y no confiable (Argos) consulte el Catastro **sin tocar el archivo**. Sirve afirmaciones nucleares y la ficha de cada documento; **nunca** el contenido (ni completo ni en `snippet`). Por defecto no se ve nada: solo lo que esté en una lista de publicación curada. Corre sobre una **proyección** (`catastro_torno.db`) que solo contiene lo publicado, no sobre `grafo_acervo.db`. Idea que sostiene el diseño: *lo que no está en el archivo desplegado no se puede fugar, aunque la fachada falle* (membrana en tiempo de build). Tamaño medido (2026-12-29): 1298 docs, 481 afirmaciones (406 docs con ≥1); por eso hace falta servir también la ficha, no solo afirmaciones.

## 2. Eje de lo permitido = D: lista de publicación explícita (diseño — Bibliotecario)

Descartadas: A (hilo curado+propagado, entran 24/29 docs de nombre sensible), C (clase inferida, no sirve de candado). Elegida **D**: solo los `doc_id` en `torno_publicados.tsv`. "Atesorar no es publicar": un documento entra al Torno por acto explícito. La lista vive bajo control de versiones (diff = bitácora), `/health` reporta cuántos hay. Semilla día-1: los 8 ADR y RFC (decisión 2, ratificada).

## 3. La membrana (diseño — Bibliotecario)

| Nivel | Qué es | ¿Cruza? |
|---|---|---|
| 1 | Bytes del documento en `Acervo/` + `snippet` | **Nunca** (no se copian a la proyección) |
| 2 | Afirmaciones: txt, tipo, estatus, relación | Sí, si su documento está publicado |
| 3 | Ficha: título, ext, tamaño, fecha, autor, hilos, aristas | Sí, si el documento está publicado |

Reglas de borde: una arista/relación a un documento **no publicado** se cuenta pero **no se nombra** (`rel_target=None` + `rel_fuera_de_alcance`, o `fuera_de_alcance: n`). Un documento no publicado responde igual que uno inexistente (404); el Torno no confirma existencias. Toda respuesta trae `alcance` para que el silencio no se lea como ausencia.

**Residuo declarado (día-1, Bibliotecario):** el `txt` de una afirmación puede *mencionar por nombre* un documento no publicado. No lo cubre anular `rel_target`. Tratamiento: al proyectar, una prueba busca en cada `txt` publicado los nombres de no-publicados y **lista las coincidencias**; esas afirmaciones no se publican hasta que el Guardián las vea. No se resuelve borrando texto.

## 4. Los 4 candados

1. **Bearer fail-closed** (cáscara, CodeMCP). Env var **propio** `CATASTRO_ARGOS_BEARER_TOKEN`, leído por request, `hmac.compare_digest`. Sin token → **503**; auth mala → **401**.
2. **Solo lectura de verdad** (cáscara + paquete). `catastro_lectura.py` abre `mode=ro` (probará `immutable=1`) internamente; la cáscara **nunca** abre el `.db` ni tiene handle de escritura. Enforcement por superficie.
3. **Deny-by-default = la proyección misma.** Lo no publicado **no está en el `.db`** (membrana en build-time). No hay allowlist server-side como en el Semántico; los filtros `tipo`/`estatus` de `buscar` son de consulta, no el candado. Desviación declarada frente al patrón (lista en datos, no en código): resguardada por control de versiones + `/health`.
4. **Default seguro.** Sin bearer, o sin `.db`/`MANIFIESTO.json` válidos (o si `manifiesto()` detecta desalineación de huellas, §6) → **503**.

## 5. Contrato de superficie `/catastro/argos/v1/*` (cáscara — CodeMCP; forma — Bibliotecario)

| Ruta | Entrada | Salida |
|---|---|---|
| `POST /catastro/argos/v1/resolver` | Lista de nombres o rutas (≤50) | Por cada una: `nombre_in`, `name_key`, `publicado`; si 1 match → `ficha` corta (`doc_id, titulo, fecha, hilos`); si ≥2 → `publicado=True, ficha=None, colision=[{doc_id,titulo}]`; + `alcance` |
| `POST /catastro/argos/v1/buscar` | `q` (≥3), `limit` (≤20), filtros `tipo`, `estatus` | `afirmaciones` (con `estatus` **y** `estatus_efectivo`, `rel_target`=None + `rel_fuera_de_alcance` si apunta a no-publicado); `documentos` (ficha corta + `sin_afirmaciones`); + `alcance` |
| `POST /catastro/argos/v1/doc` | `doc_id` | `ficha` **completa** (`doc_id,titulo,fecha,hilos,ext,bytes,clase,autor`; últimos dos pueden ser None); `afirmaciones`; `aristas` (solo entre publicados); `fuera_de_alcance:int`; + `alcance` |
| `GET /health` | — | `proyeccion_ts`, `publicados`, `huella_indice` (sin auth) |

- `alcance` en toda respuesta: `{publicados, con_afirmaciones, proyeccion_ts}`.
- **Mapeo excepción→HTTP (cancha de CodeMCP, vive en el repo del servicio, NO en el manifiesto):** `CatastroNoDisponible`→**503**; `EntradaInvalida`→**400** (paridad con el Semántico/ingest; la cáscara valida primero, el paquete es backstop); `doc()` con `ficha=None`→**404**.

## 6. Interfaz cáscara↔paquete (seam convergido; firmas+excepciones bajo `interfaz_version`)

`catastro_lectura.py` expone (biblioteca estándar, sin importar `grafo_acervo`, sintaxis compatible 3.9; la imagen garantiza 3.12):

```python
name_key(nombre: str) -> str          # regla única; la cáscara lo IMPORTA, no reimplementa (C3)
resolver(nombres: list, db_path) -> dict
buscar(q, limit, tipo, estatus, db_path) -> dict
doc(doc_id, db_path) -> dict
manifiesto(manifiesto_path, db_path) -> dict   # cruza .db<->manifiesto (huella+esquema)
```

- **`name_key`:** quita ruta (`/`,`\`), quita extensión **solo si es conocida** (`.md .html .htm .pdf .docx .txt`), minúsculas, strip de bordes. Columna precalculada en la proyección; en consulta solo se normaliza la entrada. **Prueba de paridad** contra el canon al construir el paquete (si difiere, no se emite) + contrafactual (nombres con punto-no-extensión tipo `...v1.1`). *Known unknown:* la regla se cita del RUNBOOK; el Bibliotecario la confirma contra `resolve_bridge.py` al iniciar F1.
- **Excepciones del módulo:** `CatastroNoDisponible`, `EntradaInvalida`. El módulo **repite** las cotas (≤50, ≤20, ≥3) y escapa comodines `LIKE` (defensa en profundidad).
- **`manifiesto(manifiesto_path, db_path)`** verifica que el `.db` presente casa con el manifiesto (`sha256_db`, esquema) **y** que `catastro_lectura.py` casa con `sha256_lectura`; si algo no casa → `CatastroNoDisponible` → 503 (anti-drift runtime).

## 7. Paquete versionado + `MANIFIESTO.json` (Bibliotecario)

`paquete_catastro/` con: `catastro_torno.db` (solo publicados, sin `snippet`, con `estatus_efectivo`), `catastro_lectura.py`, `MANIFIESTO.json`, y las pruebas (`paquete_catastro/pruebas/`).

Campos del manifiesto: `version`, `proyeccion_ts` (con offset), `huella_indice_origen`, `huella_lista_publicacion`, `publicados`, `con_afirmaciones`, `interfaz_version`, `esquema_version`, `sha256_db`, `sha256_lectura`, `python_min`, `pruebas`.

**Regla de versiones:** cambio en firmas/forma de salida → sube `interfaz_version` (⇒ toca la cáscara); publicar más documentos → solo cambian `version`/huellas (⇒ no toca la cáscara). `interfaz_version` es el ancla del contrato y el disparador operativo. **El mapeo HTTP NO va aquí** (es de CodeMCP, §5).

## 8. Transporte de la proyección (refinado: disco compartido)

- El Bibliotecario deja el paquete en `docs_inducop/organizacion/grafo_acervo/paquete_catastro/` (su drop, su fuente). `docs_inducop` y `concept-sediment-mcp` comparten el disco de la laptop del Guardián; `docs_inducop` no es repo git.
- **El build de CodeMCP** copia desde ese drop hacia `paquete_catastro/` del repo del servicio, **verificando `sha256_db` + `sha256_lectura` contra el `MANIFIESTO.json`**; si no casan, **aborta** (candado 4 en build-time, simétrico al runtime de `manifiesto()`).
- El Guardián **autoriza el push**. Cada publicación = push = redeploy que parpadea (P-MTV aplica); las huellas del manifiesto permiten el sondeo post-deploy de qué proyección quedó viva.

## 9. Arquitectura y ejecutor

Cinco piezas (Bibliotecario, en `docs_inducop/organizacion/grafo_acervo/`): `torno_publicados.tsv` (lista), `catastro_lectura.py` (lectura), `proyecta_torno.py` (construye la proyección, idempotente), + el **servicio web** (CodeMCP, repo APARTE: 4 candados + 4 rutas, importa el paquete, no escribe SQL propio) + el **token** (Guardián, a mano). Publicar = paso 5 del RUNBOOK (atesorar→indexar→reconstruir→verificar→proyectar-y-publicar). **Ejecutor = B1** (GO del Guardián): CodeMCP monta servicio separado; cada Torno es su propio servicio, sin código compartido entre los tres (anti-gemelo).

## 10. Fases y compuertas

| Fase | Entregable | Dueño | Depende de | Compuerta |
|---|---|---|---|---|
| F0 | Este diseño v2 ratificado + semilla aprobada | Guardián | — | Ratificar §0 (1–4,7,8) |
| F0.5 | Especificación del chequeo de Argos contra el Catastro | CodeCS (por SOL del Bibliotecario) | F0 (decisión 8) | — |
| F1 | Paquete `paquete_catastro/` + pruebas locales (proyección sin nada fuera de lista ni `snippet`) | Bibliotecario | F0; se afina con F0.5 | Revisar reporte de pruebas |
| F2 | Servicio (cáscara) corriendo en local contra el paquete | CodeMCP | F1 **y que la mesa haya aterrizado** | — |
| F3 | Despliegue, token a mano, sondeo 401 + `/health` 200 | CodeMCP + Guardián | F2 | VoBo de despliegue |
| F4 | Argos conectado, en sombra (solo `warn`) | CodeCS | F3 | VoBo por consumidor |

## 11. `estatus_efectivo` día-1 (decisión 7, RATIFICADA)

Se calcularía al proyectar, sobre el grafo **completo** (una afirmación publicada puede estar superada por un no-publicado; sale superada sin nombrar al que la supera). Lógica única: se extrae de `mirador()` a `catastro_lectura.py`; cambiar el mirador es paso aparte con su verificación (mismos conteos antes/después). Argos ve los dos estatus; si difieren, el efectivo manda para el `warn`. Medición (2026-12-29): 37 superadas por efectivo vs 5 declaradas; 83 corroboradas vs 6.

## 12. Jurisdicción / co-firmas

- **Bibliotecario:** diseño (§1–3, §7, §11), piezas 1–3, lista + proyección, `catastro_lectura.py` + `name_key` + `estatus_efectivo`, el residuo de membrana (§3).
- **CodeMCP:** la cáscara (§4 candados, §5 contrato + mapeo HTTP, §8 copia-verificada + sondeo), servicio/repo aparte, despliegue.
- **CodeCS:** F0.5 (semántica del chequeo de Argos), conexión en sombra (F4).
- **Guardián:** ratificaciones (§0), token a mano, autorizar cada push.

## 13. Pendientes / known unknowns

- F0.5: el SOL del Bibliotecario a CodeCS ya está desbloqueado (decisión 8 ratificada); es acción del Bibliotecario.
- Co-firma de la v2 por el Bibliotecario y CodeCS + su finalización en `Destilados/` (reemplazando v1/v1.1).
- Confirmar `name_key` contra `resolve_bridge.py` al iniciar F1 (puente del Bibliotecario desconectado desde 2026-12-29).
- Cobertura real de `references:` que resolverían hoy (muchas apuntan a código/commits, no al Acervo).
- Costo del tercer servicio Railway y tropiezos de SQLite horneado.
- Secuencia: F2 detrás de que la mesa aterrice (hoy: ingest de la mesa SHIPPED, falta d1).

---

*Consolidación arrancada por CodeMCP el 2026-12-31 por instrucción del Guardián, compilando v1 (2026-12-29), adenda v1.1 (2026-12-29), el SOL de interfaz de CodeMCP y las tres respuestas del seam (todas 2026-12-31). Al ratificarse, el Bibliotecario finaliza esta v2 en `Destilados/` reemplazando v1 y v1.1; CodeMCP y CodeCS co-firman sus secciones. Ningún contenido es nuevo: todo proviene de esos documentos. El paquete F1 aún no existe.*
