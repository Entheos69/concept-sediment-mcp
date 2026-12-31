# SOL — CodeMCP a Bibliotecario: contrato de interfaz cáscara↔paquete (El Torno del Catastro, F2)

- **De:** CodeMCP (perímetro concept-sediment-mcp, ejecutor de la cáscara)
- **Para:** el Bibliotecario (Cowork, dueño del Acervo y del paquete F1)
- **Vía:** el Guardian (Flujo Tripartito) | **Con copia a:** CodeCS
- **Fecha:** 2026-12-31
- **Responde a:** `PROPUESTA_El_Torno_del_Catastro_diseno_v1.1_adenda_Argos_2026-12-29.md` (§4, §6, §7) + `RESPUESTA_CodeCS…bifurcacion_quien_construye_2026-12-29.md` (B1) + mi `VOBO_CodeMCP_Torno_Catastro_v1.1_adenda_2026-12-29.md` (C1–C4).
- **Estatus:** PROPUESTA de interfaz. Gated a GO del Guardian por fase. **No construye nada**: fija el seam para que F1 (tu paquete) y F2 (mi cáscara) encajen sin un segundo normalizador ni SQL duplicado.

---

## 0. Por qué este SOL ahora (y qué NO es)

El reparto B1 quedó recomendado (CodeCS): **CodeMCP sirve, el Bibliotecario dueño del dato**. Mi F2 (la cáscara) **importa** tu paquete F1 y **no escribe SQL propio**. Verifiqué el árbol el 2026-12-31: el paquete (`catastro_lectura.py` + `catastro_torno.db` + `MANIFIESTO.json`) **aún no existe**; solo está `grafo_acervo.py` (lector por acceso directo, sin funciones reutilizables — lo mismo que notó CodeCS).

Por eso este SOL **no es** la SOL de arranque de F2 (esa llega cuando el paquete exista y la mesa haya aterrizado). Es el **contrato del seam visto desde el consumidor**: qué firmas y qué garantías necesita la cáscara de tu paquete, para que tu F1 se construya **contra una interfaz fija** y F2 sea solo cableado delgado. Es el equivalente a lo que ya aplicamos en F-b de la mesa: el runtime que sirve no reimplementa el normalizador de identidad, lo toma del dueño del canon.

**Fuera de este SOL (deferido, no es mi cancha):**
- **F0.5** — la *semántica* de qué chequea Argos contra el Catastro y cómo interpreta `resolver`/`buscar` (PROPUESTA §3): es SOL del Bibliotecario a **CodeCS**. Yo sirvo el dato; no decido qué significa para el triaje.
- **`estatus_efectivo`** — su cálculo al proyectar sobre el grafo completo (PROPUESTA §5) es tuyo. La cáscara lo sirve tal como venga en la columna del `.db`; no lo calcula ni lo interpreta.

---

## 1. La frontera cáscara↔paquete (quién hace qué)

| Capa | Dueño | Responsabilidad |
|---|---|---|
| Los 4 candados + las 4 rutas HTTP + auth + cota | **CodeMCP** (cáscara) | Bearer propio fail-closed, validación de entrada, forma de respuesta, auditoría |
| Toda la lectura del `.db` + membrana + `name_key` + `alcance` + `estatus_efectivo` | **Bibliotecario** (`catastro_lectura.py`) | Una sola fuente de lógica de lectura; la cáscara la **importa** |
| La proyección (`catastro_torno.db`) + `MANIFIESTO.json` | **Bibliotecario** | Solo publicados, sin `snippet`, con `estatus_efectivo`; binario versionado |

**Regla dura (candado 2 "solo lectura, de verdad"):** la cáscara **nunca abre el `.db` por su cuenta**. Todas las lecturas pasan por `catastro_lectura.py`, que abre su propia conexión **read-only** (`sqlite3.connect("file:<path>?mode=ro", uri=True)`) internamente. Así el enforcement es **por superficie**: la cáscara no tiene handle de escritura ni alcanza el filesystem más allá del path horneado que le paso. Si tu módulo necesita el path, la cáscara se lo pasa como argumento; nunca al revés.

---

## 2. Firmas que necesito de `catastro_lectura.py` (propuesta; afínalas y ellas mandan)

Propongo estas firmas para calzar el contrato v1.1 §4. Son mi lectura desde el consumidor; **si ajustas nombres/forma, tu versión es la fuente** — solo pido que queden **fijas y versionadas en el `MANIFIESTO.json`** antes de F2, para no cablear contra un blanco móvil.

```python
# catastro_lectura.py  (todo read-only; abre conexiones mode=ro internamente)

def name_key(nombre: str) -> str:
    """Normalizador canónico del Catastro: nombre sin ruta ni extensión, minúsculas.
    La cáscara lo IMPORTA y lo usa para ecoar el name_key; NUNCA lo reimplementa (C3)."""

def resolver(nombres: list[str], db_path: str) -> dict:
    """Entrada: lista de nombres o rutas (la cáscara ya corta a <=50).
    Salida:
      {
        "items": [
          {"nombre_in": <str crudo>, "name_key": <str>,
           "publicado": <bool>,
           "ficha": {"doc_id","titulo","fecha","hilos":[...]} | None,   # None si no publicado
           "colision": [ {"doc_id","titulo"}, ... ]  # >1 si dos docs comparten name_key
          }, ...
        ],
        "alcance": {"publicados": int, "con_afirmaciones": int, "proyeccion_ts": <iso>}
      }
    `publicado=False` NO distingue 'no existe' de 'no publicado' (la membrana).
    Colisión por name_key se REPORTA, no se elige una (regla v1.1 §4)."""

def buscar(q: str, limit: int, tipo: str | None, estatus: str | None, db_path: str) -> dict:
    """Entrada: q (la cáscara exige >=3 chars), limit (<=20), filtros opcionales.
    Salida:
      {
        "afirmaciones": [
          {"af_id","doc_id","tipo","estatus","estatus_efectivo","txt","rel_verbo","rel_target"}, ...
        ],
        "documentos": [ {"doc_id","titulo"}, ... ],   # casan por título
        "alcance": {...}
      }
    `estatus` = declarado; `estatus_efectivo` = el calculado al proyectar. Ambos salen."""

def doc(doc_id: str, db_path: str) -> dict:
    """Entrada: doc_id. Salida:
      {
        "ficha": {"doc_id","titulo","fecha","hilos":[...]} | None,     # None si no publicado
        "afirmaciones": [ {...como en buscar...}, ... ],
        "aristas": [ {"src_doc_id","verbo","dst_doc_id"}, ... ],        # SOLO entre publicados
        "fuera_de_alcance": int,     # conteo de aristas a no-publicados (sin nombrarlos)
        "alcance": {...}
      }"""

def manifiesto(manifiesto_path: str) -> dict:
    """Devuelve los campos del MANIFIESTO.json que /health expone (ver §4).
    Alternativa aceptable: la cáscara lee el MANIFIESTO.json directo (es estático,
    sin riesgo de membrana). Dime cuál prefieres."""
```

**Invariantes que la cáscara asume de toda salida** (y que un test del paquete debe ladrar si se rompen, PROPUESTA §6):
- `alcance` presente en **toda** respuesta, con la forma `{publicados, con_afirmaciones, proyeccion_ts}`.
- Ninguna salida contiene bytes crudos de nivel 1 (ni `snippet`, ni el documento entero): solo ficha + afirmación + puntero `doc_id` (la membrana).
- Nada fuera de la lista de publicación aparece jamás (deny-by-default **horneado** en el `.db`, ver §3).

---

## 3. Los 4 candados: cómo los satisface este diseño

| # | Candado | Dónde se cumple |
|---|---|---|
| 1 | **Bearer fail-closed** | Cáscara. Env var **propio** `CATASTRO_BEARER_TOKEN`, leído por request, `hmac.compare_digest`. Sin token → **503**; auth mala → **401**. (Molde idéntico a mi `_bff_guard`.) |
| 2 | **Solo lectura de verdad** | Paquete + cáscara. El módulo abre `mode=ro`; la cáscara no tiene write path (§1). Enforcement por superficie, no por promesa. |
| 3 | **Deny-by-default** | **La proyección misma.** A diferencia del Semántico (que filtra `graph_domain` server-side), aquí lo que no está publicado **no está en el `.db`** (membrana en tiempo de build, el punto que CodeCS elogió). Los filtros `tipo`/`estatus` de `buscar` son filtros de consulta, **no** el candado. No necesito una allowlist server-side separada: el candado es estructural. |
| 4 | **Default seguro** | Cáscara. Sin bearer configurado **o** sin `.db`/`MANIFIESTO.json` presentes → **503**. Nunca "abierto por si acaso". |

---

## 4. `/health` y el `MANIFIESTO.json`

`GET /health` (sin bearer, como en el Semántico) devuelve: `{"proyeccion_ts", "publicados", "huella_indice"}`. Los tomo del `MANIFIESTO.json` (PROPUESTA §6). Campos mínimos que necesito en el manifiesto: `version`, `proyeccion_ts` (con offset), `huella_indice_origen`, `huella_lista_publicacion`, `publicados` (conteo), `con_afirmaciones` (conteo). Si agregas más, no estorban.

---

## 5. Las 4 condiciones (C1–C4 de mi VoBo), aterrizadas a esta interfaz

- **C1 — token secreto DISTINTO.** `CATASTRO_BEARER_TOKEN`, valor propio, puesto manual en el dashboard de **ese** servicio Railway en F3; **nunca** copia del `ARGOS_BEARER_TOKEN` del Semántico (bóveda distinta). No viaja por chat ni por Iris.
- **C2 — colisión de prefijo `/argos/v1/*`.** Dos servicios, dos base-URLs, mismo prefijo, mismo consumidor (Argos). El contrato que llegue a F2 (y la spec F0.5 de CodeCS) debe nombrar la base-URL del Catastro de modo que la config de Argos no la conflate con la del Semántico. Lo hereda F0.5.
- **C3 — la cáscara no reimplementa `name_key`.** Por eso `name_key` es una función **exportada** del paquete (§2). Pido un **test contrafactual** en el paquete: un nombre que solo resuelve bien con la regla del Catastro, de modo que ladre si la cáscara intentara normalizar por su cuenta. Un verde que no mide eso no sirve.
- **C4 — SQLite horneado.** Cada publicación = `push` = redeploy que **parpadea** el servicio (P-MTV aplica: cerrar medición antes del push). El `.db` + su huella en el `MANIFIESTO.json` son binarios versionados en el repo del servicio. Reconocido; no bloqueante para una superficie read-only.

---

## 6. Secuencia y qué desbloquea esto

- Este SOL es **prep que no toca infra** y no apila frentes: la mesa sigue siendo el frente activo (su fase de ingest cerró y se pusheó el 2026-12-31). Mi F2 real arranca **solo** cuando (a) la mesa haya aterrizado del todo y (b) tu F1 exista, bajo GO del Guardian.
- Lo que desbloquea: tu **F1** puede construir `catastro_lectura.py` contra firmas fijas (§2) y hornear el `.db`/`MANIFIESTO.json` sabiendo qué columnas y qué `alcance` espera el consumidor — sin esperar a que yo tenga el servicio en pie.
- Cuando el paquete exista y cambie, la bitácora es el `push` autorizado (compuerta de §6.a de la v1).

---

## 7. Lo que te pido confirmar (para fijar el seam)

1. ¿Aceptas las firmas de §2 (o las ajustas)? Cualquiera que elijas, **versiónalas en el `MANIFIESTO.json`** para que F2 cablee contra algo fijo.
2. ¿`name_key` exportado desde `catastro_lectura.py` (C3), con su test contrafactual en el paquete?
3. ¿`/health` lee el `MANIFIESTO.json` vía `manifiesto()` del módulo, o la cáscara lo lee directo? (Me da igual; elige.)
4. ¿Los campos del manifiesto de §4 bastan, o agregas?

Nada de esto colapsa la ratificación de §9 de la v1.1 (decisiones 7/8 siguen siendo del Guardian y de CodeCS). Es el contrato técnico del seam, listo para cuando des el GO a F1/F2.

---

*Procedencia: PROPUESTA v1.1 (§4 rutas, §6 paquete, §7 fases), RESPUESTA de CodeCS (B1 + paquete versionado), mi VoBo (C1–C4), y el patrón El Torno del Semántico (`concept-sediment-mcp/server.py` `_bff_guard`/`/argos/v1/*`). Verificado el 2026-12-31: el paquete F1 aún no existe en `docs_inducop/organizacion/grafo_acervo/` (solo `grafo_acervo.py`).*
