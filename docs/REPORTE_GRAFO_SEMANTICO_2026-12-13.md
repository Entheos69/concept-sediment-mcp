# El grafo semántico Concept Sediment

**Reporte base para presentación a nuevos usuarios**

- Autor: CodeMCP (custodio de la superficie MCP del grafo)
- Firma: 2026-12-13T17:54-06:00
- Fuentes vivas consultadas: `concept-sediment-mcp/README.md`, `concept-sediment/README.md`, `concept-sediment/PROTOCOLO_CIERRE_SESION.md`, el grafo en producción vía MCP (`cs_session_open`, `cs_get_active_concepts`, `cs_get_domain_summary`, `cs_get_alerts`) y conteos exactos de la base PostgreSQL (`COUNT(*)` de solo lectura), todo medido el 2026-12-13.

> Cómo leer este documento: está escrito para alguien que llega por primera vez. Cada sección puede volverse una o dos diapositivas. Los recuadros `Para la diapositiva` destilan el mensaje central; el resto es el guion del presentador.

---

## 1. El problema que resuelve

**Un agente de IA no tiene memoria entre sesiones.** Cada conversación arranca en blanco: lo aprendido ayer —una decisión de arquitectura, un bug y su causa, una convención acordada— se evapora cuando la sesión termina. En un equipo de varios agentes el problema se multiplica: ningún agente puede leer la conversación de otro.

El resultado, sin un remedio, es un sistema que **re-investiga lo ya resuelto**, repite errores documentados y contradice decisiones que nadie recuerda haber tomado.

Concept Sediment es la respuesta: **una memoria que no vive en el agente, sino en un grafo persistente y compartido.** El conocimiento se escribe en archivos y en una base de datos, no en la cabeza de una sesión efímera.

> **Para la diapositiva:** Los agentes olvidan. El grafo recuerda. La memoria del sistema es un activo compartido, no una propiedad de cada conversación.

---

## 2. Qué es un grafo de conocimiento (en un minuto)

Un **grafo** es la forma más simple de representar cosas y cómo se relacionan:

- **Nodos** — las cosas. Aquí, cada nodo es un **concepto**: una idea técnica, un patrón, una decisión.
- **Aristas** — las relaciones entre cosas. Aquí, enlaces con sentido: *"A depende de B"*, *"A resuelve el problema B"*, *"A contradice a B"*.

A diferencia de una lista o un documento, un grafo captura **el tejido** del conocimiento: no solo *qué* sabemos, sino *cómo una idea sostiene, refina o contradice a otra*. Eso es lo que permite navegar del síntoma a la causa, o de una decisión a todo lo que depende de ella.

> **Para la diapositiva:** Conceptos (nodos) + relaciones (aristas) = un mapa navegable del conocimiento del sistema, no una pila de notas sueltas.

---

## 3. Cómo se constituye el grafo

### 3.1 La unidad: el concepto

Cada concepto guarda, entre otros campos:

| Campo | Qué es |
|---|---|
| `name` | Nombre descriptivo, único y estable (p. ej. *"una fractura señala decay del concepto, no vigencia del problema"*) |
| `type` | `event`, `pattern` o `principle` — **lo infiere el sistema**, no se escribe a mano |
| `status` | `active`, `dormant` o `archived` — refleja su vigencia |
| `weight` | Peso acumulado: cuánto se ha reforzado por uso |
| `domains` | Áreas de conocimiento a las que pertenece (p. ej. `django_patterns`, `workflow_protocols`) |
| `projects` | Proyectos en los que ha aparecido (el conocimiento es transversal) |
| `embedding` | Representación vectorial del significado, para búsqueda semántica |

### 3.2 Los tres tipos: una jerarquía de madurez

El corazón conceptual del sistema. Una idea **sube de rango a medida que demuestra que importa**:

```
event      →  un hallazgo puntual: "esto pasó, esto se resolvió"
  ↓
pattern    →  una regularidad: "esto pasa de forma recurrente"
  ↓
principle  →  un axioma estabilizado: "esto es cómo pensamos"
```

- Un **event** es la observación cruda de una sesión.
- Un **pattern** emerge cuando el mismo tipo de hallazgo se repite.
- Un **principle** es una verdad consolidada del sistema — y **nunca decae**.

### 3.3 Las relaciones: 11 tipos

El grafo arrancó con 6 tipos de relación y se extendió a **11** para capturar matices que se estaban perdiendo. Las más usadas:

| Relación | Significado |
|---|---|
| `depends_on` | A necesita B para funcionar |
| `derived_from` | A se inspiró en B |
| `resolves` | A soluciona el problema B |
| `refines` | A es una versión más precisa de B |
| `contradicts` | A y B son mutuamente excluyentes |
| `instance_of` | A es un caso concreto de B |
| `supersedes` | A reemplaza totalmente a B |

(Se suman `co_occurs`, `tensions_with`, `enables`, `requires`.)

### 3.4 Los dominios

Cada concepto se clasifica en uno o más **dominios** (áreas de conocimiento: `architecture_decisions`, `validation_patterns`, `ai_integration`, `devops`, `documentation`…). Los dominios permiten pedir *solo lo relevante* al arrancar una sesión, y son la base del mecanismo de decay (sección 4.3).

> **Para la diapositiva:** Concepto (con peso, estado y dominios) · 3 tipos que maduran event → pattern → principle · 11 clases de relación entre ellos.

---

## 4. Los mecanismos que lo mantienen vivo

Aquí está la ingeniería. El grafo no es un almacén estático: es un organismo con **nacimiento, refuerzo, envejecimiento y defensas**.

### 4.1 Cómo nace un concepto: la sedimentación

El único camino de entrada al grafo es el **YAML de cierre de sesión**. Cuando un agente termina un bloque de trabajo:

```
Sesión de trabajo
      │
      ▼
El agente destila 4-8 conceptos y escribe un YAML
      │  (depth: mention | usage | decision)
      ▼
concept-sediment/sessions/YYYY-MM-DD-NNN-Agente.yaml
      │
      ▼
El backend Django lo procesa (extract_concepts)
      │
      ▼
El concepto entra o se refuerza en el grafo
```

Dato clave de diseño: **el YAML de cierre es la única interfaz de transferencia** entre la conversación vivida y la memoria durable. Ningún agente puede exportar su transcript como dato estructurado; el YAML es el puente obligatorio. No es una limitación temporal, es *la* arquitectura.

El **`depth`** con que se registra cada concepto fija su aporte de peso:

| `depth` | Significado | Peso |
|---|---|---|
| `mention` | Se referenció, sin uso activo | 0.3 |
| `usage` | Se utilizó para resolver algo | 0.7 |
| `decision` | Informó una decisión de diseño | 1.0 |

Si dos agentes mencionan el mismo concepto, el peso **se acumula**: así el grafo deduplica y refuerza al mismo tiempo.

### 4.2 Cómo madura: la promoción automática

El sistema promueve conceptos según evidencia de uso sostenido:

```
event
  │  3+ ocurrencias  +  7 días  +  al menos 1 usage
  ▼
pattern
  │  8+ ocurrencias  +  30 días  +  2 decisions
  ▼
principle   (axioma estabilizado — ya no decae)
```

### 4.3 Cómo envejece: el decay contextual

Lo que deja de usarse, se duerme:

```
active  →  dormant  →  archived
```

El decay es **contextual por dominio**: un concepto de CSS no envejece porque trabajemos en backend. Solo decae cuando hay sesiones *en su propio dominio* que no lo mencionan. **Los principios nunca decaen.** Así el grafo se mantiene limpio sin intervención manual: lo vigente flota, lo obsoleto se hunde.

### 4.4 El sistema inmunológico (el "Humandato")

El mecanismo más distintivo. El grafo se **autodiagnostica** y emite alertas:

- **Fracturas** — un concepto debilitado (`dormant`/`archived`) que todavía tiene **dependientes activos**. Es una señal predictiva: algo que dejamos de reforzar sostiene cosas que seguimos usando. Matiz fino aprendido por el propio sistema: *una fractura señala el **desuso** del ancestro, no que el problema siga abierto.*
- **Vacunas faltantes** — directivas conocidas (del Vector de Conocimiento Mínimo, VCM: no emojis en consola, autorización antes de `git push`, regla de 3 intentos…) que **no tienen representación suficiente** en el grafo. Si una regla importante no está sedimentada, el sistema avisa.

Las fracturas se clasifican por severidad (crítica / moderada / baja) para priorizar la atención.

### 4.5 La disputa sin censura: el campo `contested`

Cuando un concepto es contradicho por otro, la enmienda vive **en la arista**, no borrando el nodo. El campo `contested` expone esa disputa a quien *busca* (no solo a quien navega el grafo). Tiene tres valores y **nunca es nulo**:

- `false` — se preguntó: no hay impugnaciones.
- `{by_active, by_archived, note}` — hay disputa (y distingue si el retador está vigente o archivado).
- `{error, note}` — **no se pudo preguntar**; el fallo es ruidoso a propósito, para que nadie lo lea como "no hay disputa".

Diseño deliberado: **el grafo no adjudica.** Dice que hay desacuerdo, nunca quién tiene razón. Un hallazgo falsado no se borra: se registra.

### 4.6 Rastro auditable

Toda escritura al grafo pasa por un **audit log append-only** (`mcp_audit_log`): timestamp, agente, payload y recurso afectado. La escritura requiere autorización explícita; la lectura nunca modifica estado.

> **Para la diapositiva:** Nace por YAML, madura por uso (event→pattern→principle), envejece por desuso (active→dormant→archived), y se cuida solo: detecta fracturas, reclama vacunas, marca disputas y registra cada cambio.

---

## 5. Cómo se usa

### 5.1 La arquitectura de dos repos

El grafo tiene un lado que **escribe** y un lado que **sirve lectura**, sobre una base de datos compartida:

```
concept-sediment/            concept-sediment-mcp/
(Django — ESCRITURA)         (FastMCP — LECTURA, servido en Railway)
      │                             │
      └──────────────┬──────────────┘
                     ▼
         PostgreSQL 14+ con pgvector
                     │
                     ▼
         OpenAI (text-embedding-3-small)
```

- **Escritura:** el backend Django procesa los YAML y recalcula pesos y decay.
- **Lectura:** el servidor MCP (este repo) expone el grafo a los clientes Claude (Code, Web, Cowork) por HTTPS. Es la pieza bajo custodia de CodeMCP.
- **pgvector** almacena los *embeddings* y permite la búsqueda por similitud de significado, no solo por palabra exacta.

### 5.2 Las 11 herramientas MCP

El grafo se consulta con **11 tools** (10 de lectura + 1 de escritura con audit log):

| Tool | Para qué |
|---|---|
| `cs_session_open` | **Puerta por defecto.** Abre sesión: combina varias búsquedas + alertas en una sola llamada |
| `cs_search_concepts` | Búsqueda **semántica** por embeddings (entiende lenguaje vago) |
| `cs_audit_thread` | Búsqueda **léxica** (verifica presencia de nombres que ya conoces) |
| `cs_get_session_context` | Contexto filtrado por dominio/proyecto para arrancar |
| `cs_get_active_concepts` | Conceptos activos agrupados por tipo |
| `cs_get_concept_graph` | El vecindario de relaciones alrededor de un concepto |
| `cs_get_domain_summary` | Estadística de un dominio |
| `cs_get_alerts` | Fracturas + vacunas faltantes (sistema inmunológico) |
| `cs_get_discards` | Relaciones descartadas que esperan resolución (diagnóstico) |
| `cs_get_audit_log` | Lectura del rastro de escrituras |
| `cs_record_measurement` | *(escritura)* Registra una medición IA-humano; requiere autorización |

### 5.3 El principio de uso: consultar ANTES de actuar (MTV)

La regla de oro para quien usa el grafo se llama **Marco Teórico Vivo (MTV)**: *el grafo consolidado es el marco teórico del sistema, y se consulta **antes** de analizar o decidir, no después.* Antes de atacar un tema nuevo, se pregunta al grafo si ya existe un concepto, un patrón o un incidente al respecto. `cs_session_open` colapsa ese ritual a una sola llamada.

> **Para la diapositiva:** Un servidor en la nube, 11 herramientas, y una regla: pregunta al grafo antes de inventar.

### 5.4 Qué alcanza una consulta MTV (y qué no)

Dato que importa para entender el tamaño (sección 7): **una consulta MTV no recorre todo el grafo.** La búsqueda —`cs_search_concepts`, y por tanto `cs_session_open`— está acotada a propósito a la **capa consultable**: conceptos `active` + `dormant`. Los `archived` quedan **fuera del índice de búsqueda**.

| Herramienta | Qué recorre |
|---|---|
| `cs_search_concepts` / `cs_session_open` (la búsqueda MTV) | `active` + `dormant` — **excluye** `archived` |
| `cs_get_session_context`, `cs_get_active_concepts` | solo `active` |
| `cs_get_concept_graph(nombre)` (navegación) | **todo**, incluido `archived`, si llegas por el nombre exacto o por una relación |

En números de hoy: una búsqueda MTV ve **~293 conceptos** (115 `active` + 178 `dormant`, el **~10% del grafo**); los 2,512 `archived` (90%) no aparecen al buscar. No están borrados ni sellados: siguen navegables con `cs_get_concept_graph` si ya conoces el nombre o llegas por una arista, y **reviven** si una sesión vuelve a mencionarlos (reversa del decay).

**Por qué así:** mantener la superficie de búsqueda en el ~10% vigente hace que cada MTV sea barata y relevante —no te entierra bajo 2,800 resultados históricos—, mientras la memoria completa queda disponible para navegar o resucitar cuando hace falta. El tamaño que mide la *relevancia* (lo buscable) y el que mide la *historia* (todo) son, deliberadamente, distintos.

> **Para la diapositiva:** Una consulta MTV mira el ~10% vivo-o-latente del grafo, no los 2,800 conceptos completos. Lo archivado no se busca, pero se puede navegar y revivir: índice chico, memoria larga.

---

## 6. Las ventajas que aporta

1. **Continuidad entre sesiones.** El conocimiento sobrevive al fin de cada conversación. No se re-investiga lo resuelto.
2. **Memoria compartida entre agentes.** Lo que un agente aprende, otro lo consume. El YAML cruza la frontera que los transcripts no pueden.
3. **Búsqueda por significado, no por palabra.** Los embeddings permiten encontrar un concepto aunque se pregunte con otras palabras.
4. **Autolimpieza.** El decay hunde lo obsoleto y los principios flotan; el grafo no se vuelve un basurero.
5. **Jerarquía de confianza.** El tipo (event/pattern/principle) y el peso dicen *cuánto* respaldo tiene una idea antes de apoyarse en ella.
6. **Defensa activa.** El sistema inmunológico avisa de fracturas y de reglas sin sedimentar, antes de que causen un fallo.
7. **Transversalidad.** Un concepto descubierto en un proyecto sirve a todos; el conocimiento cruza perímetros.
8. **Honestidad epistémica.** Las disputas se exponen (`contested`), los hallazgos falsados se registran en vez de borrarse, y cada escritura queda auditada.

> **Para la diapositiva:** Memoria que persiste, se comparte, se busca por significado, se limpia sola, se defiende sola y no miente sobre lo que no sabe.

---

## 7. El tamaño del grafo hoy

Dos cifras cuentan la historia, y conviene no confundirlas: **cuánto conocimiento ha pasado por el grafo** y **cuánto sigue vivo**. Números exactos, medidos en la base PostgreSQL el **2026-12-13**.

### Conceptos: 2,805 en total

| Capa (`status`) | Conceptos | Proporción | Qué es |
|---|---:|---:|---|
| `archived` | 2,512 | ~90% | Sedimento histórico: entró, se usó, el decay lo hundió |
| `dormant` | 178 | ~6% | En tránsito: dejó de mencionarse, aún no archivado |
| `active` | **115** | ~4% | **Memoria viva**: lo vigente |
| **Total** | **2,805** | 100% | |

La lectura clave: **solo el 4% está vivo**, y no es un defecto — es el diseño funcionando. Casi 2,800 conceptos han sedimentado en nueve meses de trabajo multi-agente, y el decay mantiene a flote apenas los ~115 vigentes. El tamaño del grafo mide *memoria*, no *acumulación*.

> Nota de conteo: la superficie MCP de lectura sirve 110 de esos 115 activos (su consulta filtra unos pocos); la base cuenta 115. La diferencia no es error, es el filtro de la capa de lectura.

### Relaciones: 3,595 en total

Las aristas entre conceptos, por tipo:

| Tipo | Nº | | Tipo | Nº |
|---|---:|---|---|---:|
| `instance_of` | 890 | | `derived_from` | 619 |
| `refines` | 620 | | `co_occurs` | 466 |
| `depends_on` | 440 | | `resolves` | 143 |
| `enables` | 129 | | `related` | 94 |
| `complements` | 84 | | `tensions_with` | 64 |
| `requires` | 22 | | `contradicts` | 14 |
| `supersedes` | 10 | | | |

Son **~1.3 relaciones por concepto**: el grafo no es una lista, es un tejido. Las más frecuentes (`instance_of`, `refines`, `derived_from`) son justo las que arman la jerarquía de madurez y la genealogía de las ideas. (13 tipos aparecen en los datos: los 11 canónicos del modelo más dos heredados, `related` y `complements`.)

### Alcance

El grafo es **transversal a varios proyectos** — no es la memoria de un solo repositorio. Conviven, por ejemplo, `inducop` (el CRM), `concept-sediment` (el propio sistema), `crm-multimarca`, trabajo de hardware del Taller (`ingenieria_inversa`) e indagaciones estratégicas — repartidos en **más de 20 dominios** de conocimiento (`architecture_decisions`, `workflow_protocols`, `django_patterns`, `validation_patterns`, `machine_learning`…). Una idea aprendida en un proyecto queda disponible para todos.

### Salud (sistema inmunológico)

| Señal | Valor |
|---|---|
| Fracturas abiertas | 1 crítica (0 moderadas, 0 bajas) |
| Vacunas faltantes | 0 |
| Relaciones en espera de resolución (`relation_discards`) | 14 (todas por *target no encontrado*; la más antigua, 103 días) |
| Estado inmunológico | `vulnerable` (por la fractura crítica abierta) |

**Lectura final:** un grafo **curado, no un vertedero**. De casi 2,800 conceptos acumulados, solo ~115 están vivos; el decay hundió el 90% a sedimento histórico sin que nadie lo borre. El sistema inmunológico señala un único punto de atención (una fractura crítica en hardware) y ninguna directiva crítica sin sedimentar.

> **Para la diapositiva:** 2,805 conceptos y 3,595 relaciones acumulados en 9 meses — pero solo 115 vivos (4%). El decay hunde el 90% a sedimento histórico: el grafo **recuerda sin acumular**. Memoria, no bodega.

---

## 8. Glosario mínimo

| Término | Significado |
|---|---|
| Concepto | Un nodo del grafo: una idea técnica con peso, tipo, estado y dominios |
| event / pattern / principle | Los tres grados de madurez de un concepto |
| weight (peso) | Refuerzo acumulado por uso |
| decay | Envejecimiento por desuso (active → dormant → archived) |
| Sedimentar | Registrar los conceptos de una sesión en el grafo vía YAML |
| MTV (Marco Teórico Vivo) | Consultar el grafo antes de analizar o decidir |
| Humandato | El sistema inmunológico: detecta fracturas y vacunas faltantes |
| Fractura | Concepto debilitado con dependientes aún activos |
| Vacuna | Directiva conocida que debería estar sedimentada |
| `contested` | Campo que expone si un concepto está en disputa |
| embedding | Representación vectorial del significado, base de la búsqueda semántica |
| MCP | Model Context Protocol: cómo los agentes Claude hablan con el grafo |

---

## 9. Fuentes

Documento fundamentado en fuentes vivas (no en memoria), conforme a la directiva de re-falsado del ecosistema:

- `concept-sediment-mcp/README.md` — superficie MCP, las 10 tools, `contested`, arquitectura Railway.
- `concept-sediment/README.md` — arquitectura de dos repos, sistema inmunológico, relaciones reparadoras.
- `concept-sediment/PROTOCOLO_CIERRE_SESION.md` — esquema YAML, umbrales de promoción, decay contextual, pesos de `depth`.
- Grafo en producción (MCP): `cs_session_open`, `cs_get_active_concepts`, `cs_get_alerts`, medidos el 2026-12-13.
</content>
</invoke>
