"""
Concept Sediment — MCP Server

Servidor MCP con transporte Streamable HTTP (stateless, JSON responses)
para exponer el grafo de conceptos a claude.ai y otros consumidores MCP.

11 Tools (9 read + 1 write + 1 audit-read):

Tools de lectura (no modifican estado):
  - cs_search_concepts:      búsqueda semántica por query
  - cs_get_active_concepts:  conceptos activos por dominio/proyecto
  - cs_get_concept_graph:    grafo alrededor de un concepto
  - cs_get_domain_summary:   resumen narrativo de un dominio
  - cs_get_session_context:  contexto filtrado para iniciar sesión
  - cs_get_alerts:           alertas inmunológicas (fracturas + vacunas + discards C2d)
  - cs_session_open:         apertura MTV (multi-query + alerts en 1 call)
  - cs_get_discards:         lista RelationDiscard con filtros (C2e F47)
  - cs_audit_thread:         cobertura batch de un hilo de conceptos (D-T4)
  - cs_get_audit_log:        consulta read-only del audit log

Tools de escritura (con audit log append-only obligatorio):
  - cs_record_measurement:   registra medición compuesta IA-humano (D2)

Uso:
  python server.py                            # Streamable HTTP en :8000
  MCP_PORT=9000 python server.py              # Puerto custom
  DATABASE_URL=postgresql://... python server.py

Compatibilidad con claude.ai:
  URL: https://<domain>/mcp
  claude.ai soporta Streamable HTTP con SSE fallback.
"""
import hmac
import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional

from fastmcp import FastMCP
from pydantic import BaseModel, Field

from db import get_engine, get_session, dispose_engine
from queries import (
    DEGRADED_WARNING,
    search_concepts,
    search_concepts_by_text,
    get_active_concepts,
    get_concept_with_relations,
    get_domain_summary_data,
    get_session_context_data,
)
from humandato_queries import get_all_alerts
from discard_queries import get_discards_detail
from write_queries import record_measurement
from audit_queries import init_audit_log_table, get_audit_log
from mesa_fb_queries import resolve_mesa_fb
from mesa_ingest_queries import (
    init_mesa_proposal_table,
    upsert_mesa_proposal,
    get_pending_proposals,
    VALID_ACCIONES,
)

# ── Configuración ──
MCP_PORT = int(os.environ.get("MCP_PORT", os.environ.get("PORT", "8000")))
MCP_HOST = os.environ.get("MCP_HOST", "0.0.0.0")

# fastmcp >= 3.4.3 valida el header Host (protección DNS-rebinding) y responde
# 421 Misdirected Request si no está en la lista. Detrás del proxy de Railway
# el bind es 0.0.0.0 (unspecified), así que el default queda localhost-only:
# hay que declarar el dominio público explícitamente. El puerto se normaliza
# fuera del matching (dominio pelado, sin ':*').
MCP_ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get(
        "MCP_ALLOWED_HOSTS",
        "mcp-server-production-994a.up.railway.app",
    ).split(",")
    if h.strip()
]
# Origin ausente pasa la validación (clientes MCP no-browser no lo envían);
# si un cliente browser lo requiere, declararlo aquí vía env var.
MCP_ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get("MCP_ALLOWED_ORIGINS", "").split(",")
    if o.strip()
]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)


# ── Lifespan: conexión a DB + init audit log ──
@asynccontextmanager
async def app_lifespan(server):
    """Inicializa pool de conexiones + audit log al arrancar, cierra al parar."""
    engine = get_engine()
    init_audit_log_table()
    init_mesa_proposal_table()
    yield {"engine": engine}
    dispose_engine()


# ── Server MCP ──
mcp = FastMCP(
    "concept_sediment_mcp",
    lifespan=app_lifespan,
)


# ════════════════════════════════════════════════════════════════
# TOOL 1: cs_search_concepts
# ════════════════════════════════════════════════════════════════

class SearchConceptsInput(BaseModel):
    """Parámetros para búsqueda semántica de conceptos."""
    query: str = Field(
        ...,
        description="Texto de búsqueda (nombre, descripción o tema)",
        min_length=1,
        max_length=500,
    )
    domain: Optional[str] = Field(
        default=None,
        description="Filtrar por slug de dominio (ej: 'django_patterns')",
    )
    project: Optional[str] = Field(
        default=None,
        description="Filtrar por tag de proyecto (ej: 'inducop')",
    )
    limit: int = Field(default=10, ge=1, le=50)


@mcp.tool(
    name="cs_search_concepts",
    annotations={
        "title": "Search Concepts",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_search_concepts(params: SearchConceptsInput) -> str:
    """Busca conceptos en el grafo semántico.

    Usa embeddings para búsqueda por similaridad cuando están disponibles,
    con fallback a búsqueda por texto (ILIKE). Retorna conceptos con
    dominios, tipo, status, weight y similaridad.
    """
    res = search_concepts(
        query=params.query,
        domain=params.domain,
        project=params.project,
        limit=params.limit,
    )

    # search_mode/degraded/warning viajan al consumidor: un vacio en modo
    # degradado NO es evidencia de ausencia (auditoria 2026-07-14, H1).
    payload = {
        "count": res["count"],
        "query": params.query,
        "search_mode": res["search_mode"],
        "degraded": res["degraded"],
        "concepts": res["concepts"],
    }
    if res.get("warning"):
        payload["warning"] = res["warning"]

    return json.dumps(payload, ensure_ascii=False, indent=2)


# ════════════════════════════════════════════════════════════════
# TOOL 2: cs_get_active_concepts
# ════════════════════════════════════════════════════════════════

class GetActiveConceptsInput(BaseModel):
    """Parámetros para obtener conceptos activos."""
    domain: Optional[str] = Field(
        default=None,
        description="Filtrar por slug de dominio",
    )
    project: Optional[str] = Field(
        default=None,
        description="Filtrar por tag de proyecto",
    )
    concept_type: Optional[str] = Field(
        default=None,
        description="Filtrar por tipo: 'principle', 'pattern', 'event'",
    )
    limit: int = Field(default=15, ge=1, le=50)


@mcp.tool(
    name="cs_get_active_concepts",
    annotations={
        "title": "Get Active Concepts",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_get_active_concepts(params: GetActiveConceptsInput) -> str:
    """Obtiene conceptos activos organizados por nivel de sedimentación.

    Retorna conceptos con status='active' agrupados en: principios
    (nunca decaen), patrones (consolidados), eventos (recientes).
    Soporta filtrado por dominio, proyecto y tipo.
    """
    data = get_active_concepts(
        domain=params.domain,
        project=params.project,
        concept_type=params.concept_type,
        limit=params.limit,
    )
    return json.dumps(data, ensure_ascii=False, indent=2)


# ════════════════════════════════════════════════════════════════
# TOOL 3: cs_get_concept_graph
# ════════════════════════════════════════════════════════════════

class GetConceptGraphInput(BaseModel):
    """Parámetros para obtener grafo local de un concepto."""
    concept_name: str = Field(
        ...,
        description="Nombre del concepto (búsqueda parcial, case-insensitive)",
        min_length=1,
    )
    depth: int = Field(
        default=1,
        description="Profundidad: 1=directas, 2=transitivas",
        ge=1, le=3,
    )


@mcp.tool(
    name="cs_get_concept_graph",
    annotations={
        "title": "Get Concept Graph",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_get_concept_graph(params: GetConceptGraphInput) -> str:
    """Obtiene un concepto con su grafo local de relaciones.

    Retorna el concepto central con relaciones salientes y entrantes,
    tipo de relación, strength, y datos del concepto relacionado.
    recent_occurrences expone 'date' (session_date, autoral: orden/genealogia)
    e 'ingested_at' (cuando la ocurrencia entro al grafo, vigencia); no leer la
    recencia de 'date' como liveness (ver 'dates_note', C2).
    """
    data = get_concept_with_relations(
        concept_name=params.concept_name,
        depth=params.depth,
    )
    if not data:
        return json.dumps({
            "error": f"Concepto no encontrado: '{params.concept_name}'",
            "suggestion": "Usa cs_search_concepts para buscar por texto.",
        })
    return json.dumps(data, ensure_ascii=False, indent=2)


# ════════════════════════════════════════════════════════════════
# TOOL 4: cs_get_domain_summary
# ════════════════════════════════════════════════════════════════

class GetDomainSummaryInput(BaseModel):
    """Parámetros para resumen de dominio."""
    domain: str = Field(
        ...,
        description="Slug del dominio (ej: 'django_patterns', 'frontend')",
        min_length=1,
    )


@mcp.tool(
    name="cs_get_domain_summary",
    annotations={
        "title": "Get Domain Summary",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_get_domain_summary(params: GetDomainSummaryInput) -> str:
    """Resumen del estado actual de un dominio de conocimiento.

    Incluye: total de conceptos, distribución por tipo/status,
    top conceptos por weight, relaciones más fuertes, actividad reciente.
    recent_sessions expone 'date' (session_date, autoral) e 'ingested_at'
    (processed_at con fallback created_at, vigencia); ver 'recent_sessions_note' (C2).
    """
    data = get_domain_summary_data(domain=params.domain)
    if not data:
        return json.dumps({"error": f"Dominio no encontrado: '{params.domain}'"})
    return json.dumps(data, ensure_ascii=False, indent=2)


# ════════════════════════════════════════════════════════════════
# TOOL 5: cs_get_session_context
# ════════════════════════════════════════════════════════════════

class GetSessionContextInput(BaseModel):
    """Parámetros para contexto de sesión (filtrado inteligente)."""
    project: Optional[str] = Field(
        default=None,
        description="Filtrar por proyecto",
    )
    domains: Optional[list[str]] = Field(
        default=None,
        description="Dominios que se van a trabajar (filtra conceptos relevantes)",
    )
    limit: int = Field(default=20, ge=5, le=50)
    format: str = Field(
        default="markdown",
        description="'markdown' para LLM, 'json' para programático",
    )
    table: Optional[str] = Field(
        default=None,
        description=(
            "F4 (mesa): si se da el nombre de una mesa, devuelve su FICHA completa "
            "(tema, ultimo cierre, conceptos active/dormant by_project) en vez del "
            "contexto normal. Si es None (default), el contexto normal + una seccion "
            "'tables' con las mesas retomables (punteros)."
        ),
    )


@mcp.tool(
    name="cs_get_session_context",
    annotations={
        "title": "Get Session Context",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_get_session_context(params: GetSessionContextInput) -> str:
    """Genera contexto filtrado para iniciar una sesión de trabajo.

    A diferencia de get_active_concepts (que retorna todo), este tool
    filtra por los dominios que se van a trabajar, priorizando conceptos
    relevantes y reduciendo tokens innecesarios.

    Soporta formato markdown (para CONCEPTOS_ACTIVOS.md / LLM) o JSON.

    F4 (mesa): sin 'table', agrega al final una seccion 'tables' con las mesas
    retomables (punteros, rankeadas por solape+recencia). Con 'table=<nombre>',
    devuelve la FICHA de esa mesa (modo on-demand, grano A3). Aditivo y
    shadow-safe: mientras no existan mesas materializadas, el output es el de hoy.
    """
    data = get_session_context_data(
        project=params.project,
        domains=params.domains,
        limit=params.limit,
        output_format=params.format,
        table=params.table,
    )
    return data


# ════════════════════════════════════════════════════════════════
# TOOL 6: cs_get_alerts
# ════════════════════════════════════════════════════════════════

class GetAlertsInput(BaseModel):
    """Parámetros para alertas del Humandato."""
    project: Optional[str] = Field(
        default=None,
        description="Filtrar por proyecto (ej: 'inducop')",
    )


@mcp.tool(
    name="cs_get_alerts",
    annotations={
        "title": "Get Humandato Alerts",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_get_alerts(params: GetAlertsInput) -> str:
    """Alertas inmunológicas del Humandato.

    Retorna tres tipos de alerta:
    1. Fracturas: conceptos debilitados con dependientes activos
       (señal predictiva de fallo)
    2. Vacunas faltantes: directivas conocidas sin representación
       en el grafo (riesgo de violación recurrente)
    3. Aristas pending (C2d F47): RelationDiscard con tipos inválidos
       o targets no encontrados (discordancias schema-YAML)

    Invocar al inicio de cada sesión, después de cs_get_session_context.
    """
    from alerts_format import format_alerts

    return format_alerts(get_all_alerts(project=params.project))


# ════════════════════════════════════════════════════════════════
# TOOL 7: cs_session_open
# ════════════════════════════════════════════════════════════════

class SessionOpenInput(BaseModel):
    """Parámetros para apertura asistida de sesión via Marco Teórico Vivo."""
    topic: str = Field(
        ...,
        description="Tema de la sesión (label informativo, no afecta búsqueda)",
        min_length=1,
        max_length=300,
    )
    queries: list[str] = Field(
        ...,
        description=(
            "2-3 queries que reflejan el tema desde ángulos distintos. "
            "Cada query se ejecuta como cs_search_concepts y los "
            "resultados se deduplican por nombre."
        ),
        min_length=1,
        max_length=5,
    )
    domain: Optional[str] = Field(
        default=None,
        description="Filtro opcional de dominio (slug). Aplica a todas las queries.",
    )
    project: Optional[str] = Field(
        default=None,
        description="Filtro opcional de proyecto. Aplica a queries y a alertas.",
    )
    limit_per_query: int = Field(default=5, ge=1, le=15)


@mcp.tool(
    name="cs_session_open",
    annotations={
        "title": "Open Session with Living Theoretical Framework (MTV)",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_session_open(params: SessionOpenInput) -> str:
    """Apertura asistida de sesión via Marco Teórico Vivo (MTV).

    Compone múltiples cs_search_concepts (uno por query) + cs_get_alerts
    en una sola invocación. Devuelve paquete de apertura con:
      - concepts_ranked: conceptos deduplicados por nombre, rankeados
        por mejor similaridad observada entre las queries.
      - concepts_per_query: resultados crudos por query, para distinguir
        qué ángulo trajo qué.
      - alerts: alertas inmunológicas activas.

    Diseñado para reducir fricción del protocolo MTV de 3-5 tool calls
    a 1. Caller provee las queries desde ángulos distintos del tema —
    el tool NO genera ángulos internamente porque cada agente conoce
    mejor qué ángulos importan para su dominio.

    No toma decisiones metodológicas: solo compone tools existentes.
    """
    per_query_results = {}
    modes_por_query = {}
    all_concepts = {}  # name -> mejor result observado entre queries
    degradadas = []

    for q in params.queries:
        res = search_concepts(
            query=q,
            domain=params.domain,
            project=params.project,
            limit=params.limit_per_query,
        )
        results = res["concepts"]
        per_query_results[q] = results
        modes_por_query[q] = res["search_mode"]
        if res["degraded"]:
            degradadas.append(q)

        for r in results:
            name = r["name"]
            sim = r.get("similarity")
            existing = all_concepts.get(name)
            existing_sim = existing.get("similarity") if existing else None
            # Un hit lexico (similarity=None) no compite contra uno semantico:
            # antes entraba como 0.0 y se hundia al fondo del ranking "por mejor
            # similaridad", mezclando dos escalas sin decirlo (H3). Ahora solo
            # se compara sim contra sim; el lexico entra si no habia nada.
            if existing is None:
                all_concepts[name] = r
            elif sim is not None and (existing_sim is None or sim > existing_sim):
                all_concepts[name] = r

    con_sim = [r for r in all_concepts.values() if r.get("similarity") is not None]
    sin_sim = [r for r in all_concepts.values() if r.get("similarity") is None]
    deduped_ranked = (
        sorted(con_sim, key=lambda r: r["similarity"], reverse=True) + sin_sim
    )

    alerts = get_all_alerts(project=params.project)

    payload = {
        "topic": params.topic,
        "queries_count": len(params.queries),
        "concepts_total_unique": len(deduped_ranked),
        "search_modes": modes_por_query,
        "ranking_note": (
            "concepts_ranked ordena por similarity (semantica). Los hits lexicos "
            "(similarity=null) NO son comparables y van al final, sin ranking."
        ),
        "concepts_ranked": deduped_ranked,
        "concepts_per_query": per_query_results,
        "alerts": alerts,
    }
    if degradadas:
        payload["degraded"] = True
        payload["warning"] = (
            f"{len(degradadas)} de {len(params.queries)} queries corrieron DEGRADADAS "
            f"(sin motor semantico): {degradadas}. {DEGRADED_WARNING}"
        )

    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


# ════════════════════════════════════════════════════════════════
# TOOL 8: cs_get_discards (C2e F47)
# ════════════════════════════════════════════════════════════════

class GetDiscardsInput(BaseModel):
    """Parámetros para consulta de RelationDiscard."""
    reason: Optional[str] = Field(
        default=None,
        description="Filtro por reason: 'unknown_type' | 'target_not_found'",
    )
    status: Optional[str] = Field(
        default="pending",
        description="Filtro por resolution_status (default: 'pending')",
    )
    project: Optional[str] = Field(
        default=None,
        description="Filtro por proyecto via session_id prefix",
    )
    limit: int = Field(default=50, ge=1, le=200)


@mcp.tool(
    name="cs_get_discards",
    annotations={
        "title": "Get Relation Discards (F47)",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_get_discards(params: GetDiscardsInput) -> str:
    """Lista RelationDiscard con filtros (C2e F47).

    Retorna aristas que el extractor no pudo procesar inmediatamente
    debido a tipo de relación inválido o target no encontrado.

    Campos diseñados para visualización (contrato F47 §7.3, decisión
    Guardian B3.3 delta). Útil para Bibliotecario, Mirador, agentes
    que necesiten inspeccionar discordancias estructuradamente.

    Por default retorna solo 'pending' — aristas pendientes de decisión
    Guardian. Filtrar por status='mapped_to_alias' o 'promoted_to_enum'
    para ver aristas ya resueltas.
    """
    data = get_discards_detail(
        reason=params.reason,
        status=params.status,
        project=params.project,
        limit=params.limit,
    )
    return json.dumps(data, ensure_ascii=False, indent=2, default=str)


# ════════════════════════════════════════════════════════════════
# TOOL 9: cs_audit_thread
# ════════════════════════════════════════════════════════════════

class AuditThreadInput(BaseModel):
    """Parámetros para auditar cobertura de un hilo de conceptos en el grafo."""
    concepts: list[str] = Field(
        ...,
        description=(
            "Nombres (o substrings) de los conceptos del hilo que se "
            "quieren verificar. Búsqueda por texto ILIKE — útil cuando "
            "se conocen los nombres exactos o aproximados, a diferencia "
            "de cs_search_concepts que usa embeddings."
        ),
        min_length=1,
        max_length=20,
    )
    project: Optional[str] = Field(
        default=None,
        description="Filtra por proyecto (aplica a todas las búsquedas)",
    )
    include_graph: bool = Field(
        default=True,
        description=(
            "Si True, para el top match de cada concepto agrega "
            "relaciones entrantes/salientes (top 5) y ocurrencias "
            "recientes (top 3). Si False, solo presencia y metadata."
        ),
    )


def _thread_coverage(concepts: list, project: Optional[str], include_graph: bool) -> dict:
    """Compone la cobertura de un hilo (presencia + trayectoria por concepto).

    Fuente UNICA de logica para `cs_audit_thread` (tool MCP) y `/argos/v1/thread`
    (El Torno). Devuelve el dict estructurado; el caller decide serializacion y
    scoping: la tool NO filtra, El Torno aplica la allowlist propia de Argos.
    """
    coverage = []
    by_status = {
        "active": 0,
        "dormant": 0,
        "archived": 0,
        "no_encontrado": 0,
    }

    for concept_name in concepts:
        results = search_concepts_by_text(
            query=concept_name,
            project=project,
            limit=3,
        )

        if not results:
            coverage.append({
                "thread_name": concept_name,
                "status": "no_encontrado",
                "matches": [],
            })
            by_status["no_encontrado"] += 1
            continue

        top = results[0]
        entry = {
            "thread_name": concept_name,
            "matched_concept": top["name"],
            "status": top["status"],
            "weight": top["weight"],
            "type": top["type"],
            "domains": top["domains"],
            "last_seen": top.get("last_seen"),
            "alt_matches": [r["name"] for r in results[1:]],
        }
        by_status[top["status"]] = by_status.get(top["status"], 0) + 1

        if include_graph:
            graph_data = get_concept_with_relations(
                concept_name=top["name"],
                depth=1,
            )
            if graph_data:
                out = graph_data["outgoing_relations"]
                inc = graph_data["incoming_relations"]
                occ = graph_data["recent_occurrences"]

                entry["outgoing_relations"] = out[:5]
                entry["incoming_relations"] = inc[:5]
                entry["recent_occurrences"] = occ[:3]

                # Esta es la logica que MIDE cobertura: recortar su propia
                # medicion sin declararlo la volvia complice del hueco que
                # busca (H4). Un concepto con 12 relaciones se reportaba con 5,
                # en silencio.
                entry["relations_totals"] = {
                    "outgoing_total": len(out),
                    "outgoing_shown": len(entry["outgoing_relations"]),
                    "incoming_total": len(inc),
                    "incoming_shown": len(entry["incoming_relations"]),
                    "occurrences_shown": len(entry["recent_occurrences"]),
                }
                if len(out) > 5 or len(inc) > 5:
                    entry["relations_note"] = (
                        "Listado recortado a 5 por sentido. Usa cs_get_concept_graph "
                        "para el grafo local completo."
                    )

        coverage.append(entry)

    return {
        "summary": {
            "total_thread_items": len(concepts),
            "found_in_graph": len(concepts) - by_status["no_encontrado"],
            "missing_from_graph": by_status["no_encontrado"],
            "by_status": by_status,
        },
        "coverage": coverage,
    }


@mcp.tool(
    name="cs_audit_thread",
    annotations={
        "title": "Audit Thread Coverage",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_audit_thread(params: AuditThreadInput) -> str:
    """Audita en una sola llamada la cobertura de un hilo de conceptos.

    Para cada nombre de concepto en la lista:
      - Busca por texto ILIKE (top 3 matches)
      - Reporta status, weight, type, dominios, last_seen del top match
      - Lista alternative matches por nombre
      - Si include_graph: agrega relaciones y ocurrencias del top match

    Sustituye los pasos manuales de Tactic 011 (auditoría manual de hilo).
    Diseñado para implementar la norma D-T4 (chequeo recursivo pre-sesión).

    Caller provee la lista de conceptos esperados — el tool no infiere
    el hilo, solo verifica la presencia y trayectoria de lo que se pide.
    No toma decisiones metodológicas: solo compone tools existentes.
    """
    return json.dumps(
        _thread_coverage(params.concepts, params.project, params.include_graph),
        ensure_ascii=False,
        indent=2,
        default=str,
    )


# ════════════════════════════════════════════════════════════════
# WRITE TOOLS (con audit log append-only obligatorio)
# ════════════════════════════════════════════════════════════════
#
# Disciplina §2 del Estratega: tools write con prefijo cs_record_*/
# cs_promote_*, módulo separado (write_queries.py), audit log obligatorio.
#
# Cada invocación registra entrada en mcp_audit_log con timestamp, agent,
# payload, target_id. Append-only por convención de código.
# ════════════════════════════════════════════════════════════════

# ════════════════════════════════════════════════════════════════
# TOOL 10: cs_record_measurement (write)
# ════════════════════════════════════════════════════════════════

class RecordMeasurementInput(BaseModel):
    """Parámetros para registrar medición compuesta IA-humano."""
    contexto: str = Field(
        ...,
        description=(
            "Descripción del problema/sesión donde ocurrió la medición. "
            "Sin schema interno (per protocolo Estratega §5)."
        ),
        min_length=1,
    )
    outcome: str = Field(
        ...,
        description=(
            "Uno de: 'resolvio', 'resolvio_parcial', 'no_resolvio', "
            "'aun_no_observable'. Mutuamente excluyentes (protocolo Estratega §3)."
        ),
    )
    contribucion_ia: str = Field(
        default="",
        description="Aporte de la IA (superposición propuesta). Puede ser vacío.",
    )
    contribucion_humana: str = Field(
        default="",
        description="Aporte del humano (colapso elegido + criterio). Puede ser vacío.",
    )
    project: str = Field(
        default="",
        description="Tag de proyecto (ej: 'inducop', 'concept-sediment-mcp')",
        max_length=50,
    )
    domains: Optional[list[str]] = Field(
        default=None,
        description=(
            "Lista de slugs de graph_domain. Cada slug debe existir; si "
            "alguno no existe, falla la medición completa (no se crean "
            "domains silenciosamente)."
        ),
    )
    agent: str = Field(
        default="unknown",
        description=(
            "Caller declara su identidad (CodeMCP, CodeCS, Cowork, Bib, "
            "Web, ...). Queda en audit log para trazabilidad."
        ),
        max_length=50,
    )


@mcp.tool(
    name="cs_record_measurement",
    annotations={
        "title": "Record IA-Human Measurement",
        "readOnlyHint": False,
        "destructiveHint": False,
        "idempotentHint": False,
        "openWorldHint": False,
    },
)
def cs_record_measurement(params: RecordMeasurementInput) -> str:
    """Registra una medición compuesta IA-humano en graph_measurement.

    Per protocolo Estratega §4 y schema D2 agnóstico al operador
    (concepto active w:1.0 en grafo). NO sedimenta en grafo conceptual —
    measurements viven en tabla aparte, fuera del espacio de búsqueda
    semántica. Esto es deliberado para evitar la patología que F37
    diagnostica.

    Validaciones:
      - outcome ∈ {resolvio, resolvio_parcial, no_resolvio, aun_no_observable}
      - contexto no vacío
      - todos los domain slugs existen en graph_domain

    Cada invocación (success o failure) deja entrada en mcp_audit_log.
    Transacción atómica: si algo falla, NADA queda en graph_measurement
    pero SÍ queda registro de error en mcp_audit_log.

    NO juzga calidad del contexto/contribución, NO infiere outcome,
    NO sub-categoriza (per protocolo Estratega §5 — no validador automático).
    """
    try:
        result = record_measurement(
            contexto=params.contexto,
            outcome=params.outcome,
            contribucion_ia=params.contribucion_ia,
            contribucion_humana=params.contribucion_humana,
            project=params.project,
            domains=params.domains,
            agent=params.agent,
        )
        return json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2)
    except ValueError as e:
        return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False, indent=2)


# ════════════════════════════════════════════════════════════════
# AUDIT TOOLS (read-only sobre mcp_audit_log)
# ════════════════════════════════════════════════════════════════

# ════════════════════════════════════════════════════════════════
# TOOL 11: cs_get_audit_log (read)
# ════════════════════════════════════════════════════════════════

class GetAuditLogInput(BaseModel):
    """Parámetros para consulta del audit log."""
    agent: Optional[str] = Field(
        default=None,
        description="Filtrar por agent (ej: 'CodeMCP', 'CodeCS')",
    )
    tool_name: Optional[str] = Field(
        default=None,
        description="Filtrar por nombre exacto del tool (ej: 'cs_record_measurement')",
    )
    target_id: Optional[str] = Field(
        default=None,
        description="Filtrar por UUID del recurso afectado (ej: measurement.id)",
    )
    success: Optional[bool] = Field(
        default=None,
        description="Filtrar por éxito (true) o fracaso (false) del write",
    )
    since: Optional[str] = Field(
        default=None,
        description="ISO datetime — solo entradas posteriores (ej: '2026-04-25T00:00:00')",
    )
    limit: int = Field(default=50, ge=1, le=200)


@mcp.tool(
    name="cs_get_audit_log",
    annotations={
        "title": "Get MCP Audit Log",
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    },
)
def cs_get_audit_log(params: GetAuditLogInput) -> str:
    """Consulta read-only del audit log de write tools.

    Permite verificar: qué agentes invocaron qué writes, con qué payload,
    cuáles tuvieron éxito, qué errores produjeron. Base operativa de D5
    (revisabilidad de matriz centaura) cuando llegue.

    Append-only: las entradas no se editan ni borran. Esta tool solo
    consulta — no modifica estado.
    """
    rows = get_audit_log(
        agent=params.agent,
        tool_name=params.tool_name,
        target_id=params.target_id,
        success=params.success,
        since=params.since,
        limit=params.limit,
    )
    return json.dumps({
        "count": len(rows),
        "entries": rows,
    }, ensure_ascii=False, indent=2, default=str)


# ── App con health check + MCP ──
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

async def health(request):
    return JSONResponse({
        "status": "ok",
        "service": "concept_sediment_mcp",
        "version": "1.0.0",
    })


# ════════════════════════════════════════════════════════════════
# SUPERFICIE BFF (REST read-only) para el Proxy BFF del Hub Django
# ════════════════════════════════════════════════════════════════
# Contrato: docs vuelo/RESPUESTA_CodeMCP_contrato_lectura_hub_2026-12-11
# (SOL Antigravity 2026-12-02, Opcion B). Django (servicio web, autenticado)
# consulta server-to-server; el navegador del colaborador NUNCA habla con este
# server. En vez de exponer el sobre MCP a un cliente `requests`, se sirven dos
# endpoints REST planos con bearer.
#
# Decisiones de diseño:
#   - Auth por bearer: el MCP no tiene auth de aplicacion (solo host-guard anti
#     DNS-rebinding). Este endpoint la AÑADE. Fail-closed: sin BFF_BEARER_TOKEN
#     NO sirve (503), nunca "abierto por defecto" (S209 deny-by-default).
#   - Allowlist de dominios server-side: la respuesta nunca incluye conceptos
#     fuera de BFF_ALLOWED_DOMAINS. Django no necesita post-filtrar.
#   - Reusa search_concepts / get_concept_with_relations: una sola fuente de
#     logica, sin duplicar lo que ya sirven las tools MCP.
#   - NO va detras del host-guard del MCP (ese protege el canal MCP contra
#     browser-rebinding, que no aplica a un POST server-to-server autenticado),
#     y asi el healthcheck de Railway sigue libre. El gate aqui es el bearer.

# Allowlist fija (S209, SOL 2026-12-02 §4). Hardcodeada a proposito: una allowlist
# deny-by-default no debe driftear via env sin pasar por code review.
BFF_ALLOWED_DOMAINS = frozenset({
    "business_logic",
    "customer_intel",
    "documentation",
    "ux_patterns",
    "workflow_protocols",
    "user_communication",
})

# Pool de candidatos antes de filtrar por allowlist. El semantico ya corta en
# similarity >= 0.3, asi que el pool esta acotado; pedimos el techo (50) para
# maximizar recall dentro de la allowlist antes de truncar al limit del cliente.
BFF_CANDIDATE_LIMIT = 50


def _bff_token_ok(auth_header: Optional[str], env_var: str = "BFF_BEARER_TOKEN"):
    """Verifica el bearer contra `env_var` (leido por request, no al import).

    `env_var` permite que una segunda superficie (Argos, `ARGOS_BEARER_TOKEN`)
    reuse exactamente esta logica con su PROPIO secreto, sin duplicar el
    chequeo en tiempo constante. El default preserva el comportamiento del Hub.

    Returns:
        None  -> el server NO esta configurado (sin token) -> fail-closed (503)
        False -> token ausente o invalido (401)
        True  -> autorizado
    """
    expected = os.environ.get(env_var, "").strip()
    if not expected:
        return None
    if not auth_header or not auth_header.startswith("Bearer "):
        return False
    presented = auth_header[len("Bearer "):].strip()
    # compare_digest: comparacion en tiempo constante (anti timing attack).
    return hmac.compare_digest(presented, expected)


def _bff_filter_allowlist(concepts: list, limit: int) -> list:
    """Deja solo conceptos cuyo dominio intersecte la allowlist; trunca a limit.

    Los candidatos vienen pre-ordenados por similaridad, asi que truncar al
    vuelo preserva el ranking de los allowlisted top-`limit`.
    """
    out = []
    for c in concepts:
        domains = c.get("domains") or []
        if any(d in BFF_ALLOWED_DOMAINS for d in domains):
            out.append(c)
            if len(out) >= limit:
                break
    return out


def _bff_search_payload(query: str, limit: int) -> dict:
    """Busqueda semantica + filtro allowlist. Misma forma que cs_search_concepts."""
    res = search_concepts(
        query=query,
        domain=None,
        project=None,
        limit=BFF_CANDIDATE_LIMIT,
    )
    filtered = _bff_filter_allowlist(res["concepts"], limit)
    payload = {
        "count": len(filtered),
        "query": query,
        "search_mode": res["search_mode"],
        "degraded": res["degraded"],
        "concepts": filtered,
    }
    if res.get("warning"):
        payload["warning"] = res["warning"]
    return payload


async def _bff_guard(request, env_var: str = "BFF_BEARER_TOKEN", service: str = "BFF"):
    """Devuelve una JSONResponse de rechazo, o None si el request esta autorizado.

    `env_var`/`service` permiten reusar el guard fail-closed para la superficie
    Argos (bearer y etiqueta propios). Mismo contrato: None=503, False=401.
    """
    auth = _bff_token_ok(request.headers.get("Authorization"), env_var)
    if auth is None:
        return JSONResponse(
            {"error": f"{service} no configurado en el servidor"}, status_code=503
        )
    if not auth:
        return JSONResponse({"error": "no autorizado"}, status_code=401)
    return None


async def bff_search(request):
    rejected = await _bff_guard(request)
    if rejected is not None:
        return rejected
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse({"error": "JSON invalido"}, status_code=400)
    query = (body.get("query") or "").strip() if isinstance(body, dict) else ""
    if not query:
        return JSONResponse({"error": "campo 'query' requerido"}, status_code=400)
    limit = body.get("limit", 10)
    if isinstance(limit, bool) or not isinstance(limit, int) or not (1 <= limit <= 50):
        return JSONResponse(
            {"error": "campo 'limit' fuera de rango (1-50)"}, status_code=400
        )
    try:
        payload = _bff_search_payload(query, limit)
    except Exception:  # noqa: BLE001
        logging.exception("bff_search backend fallo")
        return JSONResponse({"error": "backend no disponible"}, status_code=503)
    return JSONResponse(payload)


async def bff_graph(request):
    rejected = await _bff_guard(request)
    if rejected is not None:
        return rejected
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse({"error": "JSON invalido"}, status_code=400)
    concept_name = (
        (body.get("concept_name") or "").strip() if isinstance(body, dict) else ""
    )
    if not concept_name:
        return JSONResponse(
            {"error": "campo 'concept_name' requerido"}, status_code=400
        )
    depth = body.get("depth", 1)
    if isinstance(depth, bool) or not isinstance(depth, int) or not (1 <= depth <= 3):
        return JSONResponse(
            {"error": "campo 'depth' fuera de rango (1-3)"}, status_code=400
        )
    try:
        data = get_concept_with_relations(concept_name=concept_name, depth=depth)
    except Exception:  # noqa: BLE001
        logging.exception("bff_graph backend fallo")
        return JSONResponse({"error": "backend no disponible"}, status_code=503)
    if not data:
        return JSONResponse(
            {
                "error": f"Concepto no encontrado: '{concept_name}'",
                "suggestion": "Usa /bff/v1/search para buscar por texto.",
            },
            status_code=404,
        )
    return JSONResponse(data)


# ════════════════════════════════════════════════════════════════
# SUPERFICIE ARGOS (REST read-only) — intake/triaje (RFC Argos, F2)
# ════════════════════════════════════════════════════════════════
# Contrato: RFC_intake_triaje_preproceso.md §1.4.1 (CodeMCP, Guardian
# 2026-12-17). Argos (arnes de pre-proceso, NO confiable) consume El Torno
# read-only para triar YAMLs entrantes; NUNCA /mcp (ahi vive el write tool
# cs_record_measurement y romperia el enforcement).
#
# POR QUE SUPERFICIE SEPARADA (decision Guardian 2026-12-18): es CONSECUENCIA
# de la estrategia fail-closed, no preferencia. thread/alerts exponen senal
# interna mas rica (hilo completo, vacunas VCM, fracturas) que el search/graph
# de cara al colaborador del Hub. Bearer y allowlist PROPIOS aislan: una fuga
# del bearer del Hub NO alcanza la superficie de triaje, y viceversa.
#   - Bearer propio: ARGOS_BEARER_TOKEN (fail-closed; sin el, 503).
#   - El Hub BFF (S209, 6 dominios) NO se toca: ARGOS_ALLOWED_DOMAINS es una
#     frozenset SEPARADA (hoy misma semilla, para poder driftear independiente).
#   - /argos/v1/thread: filtra por la allowlist Argos y DECLARA out_of_scope
#     (no cegar en silencio — misma leccion H4 de _thread_coverage).
#   - /argos/v1/alerts: SIN filtrar (decision Guardian 2026-12-18). Las alertas
#     son senal de SISTEMA (vacunas/fracturas/aristas), no contenido de dominio;
#     el aislamiento lo da el bearer/ruta aparte, no una allowlist de dominios.

# Allowlist propia de Argos. SEPARADA de BFF_ALLOWED_DOMAINS a proposito:
# el objetivo (RFC §1.4.1) es que crezca con el alta de proyecto/mesa, pero esa
# ceremonia no existe en codigo (caveat CodeCS 2026-12-17) -> interim EXPLICITA,
# default-deny, semilla = los dominios activos de hoy. Crecerla es un edit con
# code review, nunca drift via env.
ARGOS_ALLOWED_DOMAINS = frozenset({
    "business_logic",
    "customer_intel",
    "documentation",
    "ux_patterns",
    "workflow_protocols",
    "user_communication",
})


class _SafeJSONResponse(JSONResponse):
    """JSONResponse tolerante a datetimes/UUID (default=str).

    get_all_alerts / _thread_coverage pueden traer tipos no-JSON nativos segun
    el backend; esto evita un 500 por serializacion en la superficie Argos.
    """

    def render(self, content) -> bytes:
        return json.dumps(
            content, ensure_ascii=False, default=str
        ).encode("utf-8")


def _in_argos_scope(domains: Optional[list]) -> bool:
    """True si algun dominio del concepto intersecta la allowlist de Argos."""
    return any(d in ARGOS_ALLOWED_DOMAINS for d in (domains or []))


async def argos_thread(request):
    """POST /argos/v1/thread — respalda cs_audit_thread, scoped a Argos.

    Filtra la cobertura por ARGOS_ALLOWED_DOMAINS y reporta out_of_scope para
    no cegar al triaje en silencio. Los no_encontrado NO son out_of_scope
    (ausencia legitima, no recorte de scope).
    """
    rejected = await _bff_guard(request, env_var="ARGOS_BEARER_TOKEN", service="Argos")
    if rejected is not None:
        return rejected
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse({"error": "JSON invalido"}, status_code=400)
    concepts = body.get("concepts") if isinstance(body, dict) else None
    if not isinstance(concepts, list) or not (1 <= len(concepts) <= 20):
        return JSONResponse(
            {"error": "campo 'concepts' requerido (lista de 1-20)"}, status_code=400
        )
    if not all(isinstance(c, str) and c.strip() for c in concepts):
        return JSONResponse(
            {"error": "cada item de 'concepts' debe ser texto no vacio"},
            status_code=400,
        )
    project = (body.get("project") or None)
    include_graph = body.get("include_graph", True)
    if not isinstance(include_graph, bool):
        return JSONResponse(
            {"error": "campo 'include_graph' debe ser booleano"}, status_code=400
        )
    try:
        full = _thread_coverage(concepts, project, include_graph)
    except Exception:  # noqa: BLE001
        logging.exception("argos_thread backend fallo")
        return JSONResponse({"error": "backend no disponible"}, status_code=503)

    kept = []
    out_of_scope = 0
    for entry in full["coverage"]:
        if entry["status"] == "no_encontrado" or _in_argos_scope(entry.get("domains")):
            kept.append(entry)
        else:
            out_of_scope += 1

    by_status = {"active": 0, "dormant": 0, "archived": 0, "no_encontrado": 0}
    for entry in kept:
        by_status[entry["status"]] = by_status.get(entry["status"], 0) + 1

    payload = {
        "summary": {
            "total_thread_items": len(concepts),
            "found_in_scope": len(kept) - by_status["no_encontrado"],
            "missing_from_graph": by_status["no_encontrado"],
            "out_of_scope": out_of_scope,
            "by_status": by_status,
        },
        "coverage": kept,
    }
    return _SafeJSONResponse(payload)


async def argos_alerts(request):
    """POST /argos/v1/alerts — respalda cs_get_alerts, SIN filtrar por dominio.

    Devuelve el dict estructurado de get_all_alerts (fracturas/vacunas/aristas
    pending) para consumo programatico del triaje. El aislamiento lo da el
    bearer propio, no una allowlist (decision Guardian 2026-12-18).
    """
    rejected = await _bff_guard(request, env_var="ARGOS_BEARER_TOKEN", service="Argos")
    if rejected is not None:
        return rejected
    # Body opcional: {"project": "..."} o vacio.
    project = None
    try:
        body = await request.json()
        if isinstance(body, dict):
            project = body.get("project") or None
    except Exception:  # noqa: BLE001
        project = None  # sin body -> todas las alertas
    try:
        data = get_all_alerts(project=project)
    except Exception:  # noqa: BLE001
        logging.exception("argos_alerts backend fallo")
        return JSONResponse({"error": "backend no disponible"}, status_code=503)
    return _SafeJSONResponse(data)


async def argos_mesa_resolve(request):
    """POST /argos/v1/mesa_resolve — candado MTV-de-mesa (F-b), scoped a Argos.

    Resuelve `etiqueta` (NOMBRE de la mesa) + los `concepts` del item contra las
    mesas VIVAS y devuelve `candidatas` con score CRUDO + `exact_match`. NO aplica
    tau ni emite `resolucion`: eso es de Argos (ACUERDO CodeCS<->CodeMCP 2026-12-29 §3).

    Opcion B (2026-12-29): la Mesa NO tiene slug (identidad = `name` unico). La
    etiqueta es el NOMBRE crudo de la mesa; el backend la compara por igualdad
    exacta contra graph_mesa.name tras `.strip()` de bordes (la unica normalizacion
    compartida con el sembrado). No se exige slug ni se normaliza de otro modo:
    reslugificar aqui seria el segundo normalizador (gemelo) sobre la interfaz.
    """
    rejected = await _bff_guard(request, env_var="ARGOS_BEARER_TOKEN", service="Argos")
    if rejected is not None:
        return rejected
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse({"error": "JSON invalido"}, status_code=400)
    if not isinstance(body, dict):
        return JSONResponse({"error": "body debe ser un objeto JSON"}, status_code=400)

    concepts = body.get("concepts")
    if not isinstance(concepts, list) or not (1 <= len(concepts) <= 50):
        return JSONResponse(
            {"error": "campo 'concepts' requerido (lista de 1-50)"}, status_code=400
        )
    if not all(isinstance(c, str) and c.strip() for c in concepts):
        return JSONResponse(
            {"error": "cada item de 'concepts' debe ser texto no vacio"},
            status_code=400,
        )

    etiqueta = body.get("etiqueta")
    if etiqueta is not None:
        if not isinstance(etiqueta, str):
            return JSONResponse(
                {"error": "campo 'etiqueta' debe ser texto"}, status_code=400
            )
        # Opcion B: la etiqueta es el NOMBRE crudo de la mesa. Solo .strip() de
        # bordes (la unica normalizacion compartida con el sembrado); mayusculas y
        # espacios internos son validos -- el backend compara por igualdad exacta
        # de graph_mesa.name. No se reslugifica aqui (gemelo sobre la interfaz).
        etiqueta = etiqueta.strip() or None

    include_archived = body.get("include_archived", False)
    if not isinstance(include_archived, bool):
        return JSONResponse(
            {"error": "campo 'include_archived' debe ser booleano"}, status_code=400
        )

    try:
        payload = resolve_mesa_fb(etiqueta, concepts, include_archived)
    except Exception:  # noqa: BLE001
        logging.exception("argos_mesa_resolve backend fallo")
        return JSONResponse({"error": "backend no disponible"}, status_code=503)
    return _SafeJSONResponse(payload)


# Cota de tamano del ingest (ACUERDO §1: "validacion Pydantic + cota de tamano").
# Un emit es un subconjunto del entry del ledger (emit_id + <=50 conceptos +
# mesa_propuesta pequena); 64 KiB es techo holgado y corta payloads abusivos
# antes de parsear JSON. Fail-closed: excedido -> 413, no se lee el cuerpo.
MAX_INGEST_BYTES = 64 * 1024


def _derive_project_from_session(session_id: Optional[str]) -> Optional[str]:
    """Prefijo de project del session_id (patron vivo en cs_get_discards).

    El convenio es `session_id` = `{project}-{resto}` (el filtro usa LIKE
    '{project}-%'), asi que el project es el prefijo hasta el primer guion.
    """
    if not session_id:
        return None
    return session_id.split("-", 1)[0] or None


async def argos_mesa_ingest(request):
    """POST /argos/v1/mesa_ingest — valvula push-at-emit (A'), scoped a Argos.

    Superficie de ESCRITURA SEPARADA y de proposito unico (ACUERDO 83aa8c3 §1):
    upsert idempotente SOLO a mcp_mesa_proposal (candado I1: nunca graph_*),
    bearer fail-closed, cota de tamano, validacion de campos, auditada. El Torno
    (/bff, /argos/v1/thread, /argos/v1/alerts) sigue read-only: esta es otra ruta.

    Idempotente por `emit_id` -> el reintento-desde-ledger de Argos es seguro.
    El `estatus` se fuerza a 'pending' en el backend; `confirmed` lo deriva d1.
    """
    rejected = await _bff_guard(request, env_var="ARGOS_BEARER_TOKEN", service="Argos")
    if rejected is not None:
        return rejected

    # Cota de tamano ANTES de parsear (fail-closed sobre cuerpo abusivo).
    raw_body = await request.body()
    if len(raw_body) > MAX_INGEST_BYTES:
        return JSONResponse(
            {"error": f"payload excede la cota de {MAX_INGEST_BYTES} bytes"},
            status_code=413,
        )
    try:
        body = json.loads(raw_body) if raw_body else None
    except Exception:  # noqa: BLE001
        return JSONResponse({"error": "JSON invalido"}, status_code=400)
    if not isinstance(body, dict):
        return JSONResponse({"error": "body debe ser un objeto JSON"}, status_code=400)

    # emit_id: clave del upsert idempotente (PK, VARCHAR(128)).
    emit_id = body.get("emit_id")
    if not isinstance(emit_id, str) or not emit_id.strip():
        return JSONResponse(
            {"error": "campo 'emit_id' requerido (texto no vacio)"}, status_code=400
        )
    emit_id = emit_id.strip()
    if len(emit_id) > 128:
        return JSONResponse(
            {"error": "campo 'emit_id' excede 128 caracteres"}, status_code=400
        )

    # concepts: nombres exactos (mismo rango que mesa_resolve: 1-50).
    concepts = body.get("concepts")
    if not isinstance(concepts, list) or not (1 <= len(concepts) <= 50):
        return JSONResponse(
            {"error": "campo 'concepts' requerido (lista de 1-50)"}, status_code=400
        )
    if not all(isinstance(c, str) and c.strip() for c in concepts):
        return JSONResponse(
            {"error": "cada item de 'concepts' debe ser texto no vacio"},
            status_code=400,
        )

    # session_id (opcional, VARCHAR(200)): alimenta el fallback de project.
    session_id = body.get("session_id")
    if session_id is not None:
        if not isinstance(session_id, str):
            return JSONResponse(
                {"error": "campo 'session_id' debe ser texto"}, status_code=400
            )
        session_id = session_id.strip() or None
        if session_id and len(session_id) > 200:
            return JSONResponse(
                {"error": "campo 'session_id' excede 200 caracteres"}, status_code=400
            )

    # project: explicito del YAML si viene; si no, prefijo del session_id (§2).
    project = body.get("project")
    if project is not None and not isinstance(project, str):
        return JSONResponse(
            {"error": "campo 'project' debe ser texto"}, status_code=400
        )
    project = (project or "").strip() or _derive_project_from_session(session_id)
    if project and len(project) > 100:
        return JSONResponse(
            {"error": "campo 'project' excede 100 caracteres"}, status_code=400
        )

    # accion (opcional): enum del emit (ACUERDO §2). VALID_ACCIONES = fuente unica.
    accion = body.get("accion")
    if accion is not None:
        if not isinstance(accion, str) or accion not in VALID_ACCIONES:
            return JSONResponse(
                {"error": f"campo 'accion' invalido (uno de {sorted(VALID_ACCIONES)})"},
                status_code=400,
            )

    # author{human,ia} (opcional).
    author = body.get("author")
    author_human = author_ia = None
    if author is not None:
        if not isinstance(author, dict):
            return JSONResponse(
                {"error": "campo 'author' debe ser un objeto"}, status_code=400
            )
        h, a = author.get("human"), author.get("ia")
        author_human = str(h)[:100] if h is not None else None
        author_ia = str(a)[:100] if a is not None else None

    # mesa_propuesta (opcional): JSONB opaco. No se valida su slug interno (la
    # Mesa no tiene slug; validarlo seria el gemelo sobre la interfaz).
    mesa_propuesta = body.get("mesa_propuesta")
    if mesa_propuesta is not None and not isinstance(mesa_propuesta, dict):
        return JSONResponse(
            {"error": "campo 'mesa_propuesta' debe ser un objeto"}, status_code=400
        )

    ts = body.get("ts")
    if ts is not None and not isinstance(ts, str):
        return JSONResponse({"error": "campo 'ts' debe ser texto ISO"}, status_code=400)

    try:
        result = upsert_mesa_proposal(
            emit_id=emit_id,
            concepts=concepts,
            raw=body,
            ts=ts,
            session_id=session_id,
            project=project,
            author_human=author_human,
            author_ia=author_ia,
            mesa_propuesta=mesa_propuesta,
            accion=accion,
            agent="Argos",
        )
    except Exception:  # noqa: BLE001
        logging.exception("argos_mesa_ingest backend fallo")
        return JSONResponse({"error": "backend no disponible"}, status_code=503)
    return _SafeJSONResponse(result)


async def argos_mesa_pending(request):
    """POST /argos/v1/mesa_pending — d1: cola de propuestas pending, scoped a Argos.

    Read-only (El Torno sigue read-only; la valvula de ingest es la unica escritura).
    Sirve mcp_mesa_proposal WHERE estatus='pending' y DERIVA `confirmed` de
    graph_mesamembership (tattooed_by_session == session_id): el flip draft->reviewed
    que tatua la sesion es el unico write de Mesa, y aqui se reconstruye el estado
    (el evento confirm del ledger NO viaja, ACUERDO §1/§4). `confirmed` no se
    almacena; se calcula por request.

    Body opcional: {"project": <str>, "include_confirmed": <bool>, "limit": <int>}.
    Por defecto (include_confirmed=false) devuelve SOLO la cola abierta.
    """
    rejected = await _bff_guard(request, env_var="ARGOS_BEARER_TOKEN", service="Argos")
    if rejected is not None:
        return rejected
    # Body opcional.
    project = None
    include_confirmed = False
    limit = 50
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        body = None
    if body is not None:
        if not isinstance(body, dict):
            return JSONResponse({"error": "body debe ser un objeto JSON"}, status_code=400)
        project = body.get("project") or None
        if project is not None and not isinstance(project, str):
            return JSONResponse({"error": "campo 'project' debe ser texto"}, status_code=400)
        include_confirmed = body.get("include_confirmed", False)
        if not isinstance(include_confirmed, bool):
            return JSONResponse(
                {"error": "campo 'include_confirmed' debe ser booleano"}, status_code=400
            )
        limit = body.get("limit", 50)
        if isinstance(limit, bool) or not isinstance(limit, int) or not (1 <= limit <= 200):
            return JSONResponse(
                {"error": "campo 'limit' fuera de rango (1-200)"}, status_code=400
            )

    try:
        payload = get_pending_proposals(project, include_confirmed, limit)
    except Exception:  # noqa: BLE001
        logging.exception("argos_mesa_pending backend fallo")
        return JSONResponse({"error": "backend no disponible"}, status_code=503)
    return _SafeJSONResponse(payload)


mcp_http = mcp.http_app(
    allowed_hosts=MCP_ALLOWED_HOSTS,
    allowed_origins=MCP_ALLOWED_ORIGINS or None,
)

app = Starlette(
    routes=[
        Route("/health", health),
        Route("/bff/v1/search", bff_search, methods=["POST"]),
        Route("/bff/v1/graph", bff_graph, methods=["POST"]),
        Route("/argos/v1/thread", argos_thread, methods=["POST"]),
        Route("/argos/v1/alerts", argos_alerts, methods=["POST"]),
        Route("/argos/v1/mesa_resolve", argos_mesa_resolve, methods=["POST"]),
        Route("/argos/v1/mesa_ingest", argos_mesa_ingest, methods=["POST"]),
        Route("/argos/v1/mesa_pending", argos_mesa_pending, methods=["POST"]),
    ],
    lifespan=mcp_http.lifespan,
)
app.mount("/", mcp_http)

if __name__ == "__main__":
    import uvicorn
    print(f"Concept Sediment MCP — on {MCP_HOST}:{MCP_PORT}")
    uvicorn.run(app, host=MCP_HOST, port=MCP_PORT)
