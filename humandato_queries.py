"""
Humandato Queries — funciones de consulta para alertas inmunologicas.

Versión SQL pura para MCP Server (sin Django ORM).

Dos tipos de alerta:
  1. Fracturas: concepto dormant/archived con dependientes activos
  2. Vacunas faltantes: directivas VCM sin representacion en el grafo
"""
import logging
from typing import Optional

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from db import get_session

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════
# VCM: Vector de Conocimiento Minimo
# ════════════════════════════════════════════════════════════════

# FUENTE DE VERDAD: tabla `graph_vcmdirective` del Postgres compartido (sembrada
# por CodeCS el 2026-07-14, 9 directivas). Se lee con load_vcm_directives().
#
# Esta constante YA NO ES FUENTE: es solo el FALLBACK si la tabla no esta
# disponible (deploy fuera de orden, BD sin migrar). Vale como red de seguridad,
# no como autoridad — puede driftear, y de hecho drifteo: fue el gemelo cross-repo
# que tenia 7 directivas contra las 9 de concept-sediment, con `name es
# identificador` y `veredicto adjudicado` ausentes, incapaces de ladrar.
#
# Cuando ambos repos lean la tabla y el Guardian lo autorice, esta lista SE BORRA
# (paso 3 del contrato). Mientras exista, no editarla para "actualizar" una
# vacuna: se edita la TABLA. Editar aqui es reabrir el gemelo.
VCM_DIRECTIVES_FALLBACK = [
    # ════════════════════════════════════════════════════════════════
    # VACUNAS GLOBALES: aplican a todos los proyectos
    # Si existen en CUALQUIER proyecto del grafo, protegen a TODOS
    # ════════════════════════════════════════════════════════════════
    {
        "name": "emoji",
        "scope": "global",
        "category": "encoding",
        "severity": "critical",
        "directive": (
            "NUNCA usar emojis en codigo, management commands, ni outputs "
            "de consola. Windows no soporta UTF-8 extendido. "
            "Causa AttributeError/UnicodeEncodeError. "
            "Usar marcadores ASCII: [OK], [ERROR], [WARN], +, -, ~"
        ),
        "min_weight": 1.0,
        "failure_history": "Recurrente. Violada en S064.",
    },
    {
        "name": "stdout.flush",
        "scope": "global",
        "category": "encoding",
        "severity": "critical",
        "directive": (
            "En management commands con output progresivo, usar "
            "self.stdout.write() + self.stdout.flush(). "
            "print() sin flush buferea en Windows."
        ),
        "min_weight": 0.7,
        "failure_history": "Documentada en sistema de diseno.",
    },
    {
        "name": "git push",
        "scope": "global",
        "category": "workflow",
        "severity": "critical",
        "directive": (
            "Git push NUNCA automatico. Requiere autorizacion explicita. "
            "Igualmente prohibido: resumenes automaticos, "
            "modificar start.sh sin consultar."
        ),
        "min_weight": 1.0,
        "failure_history": "Violada frecuentemente.",
    },
    {
        "name": "3 intentos",
        "scope": "global",
        "category": "workflow",
        "severity": "critical",
        "directive": (
            "Si algo falla 3 veces, PARAR y preguntar. "
            "NO iterar con variaciones infinitas. "
            "Contar intentos activamente."
        ),
        "min_weight": 1.0,
        "failure_history": "Violada 3 veces (S17, S18, S20).",
    },
    {
        "name": "delete()",
        "scope": "global",
        "category": "django_db",
        "severity": "high",
        "directive": (
            "NUNCA usar .delete() en produccion sin autorizacion. "
            "Preferir soft-delete o archivado."
        ),
        "min_weight": 0.3,
        "failure_history": "Documentada en sistema de diseno.",
    },
    # Estas dos faltaban aqui (gemelo divergente, detectado 2026-07-14).
    # Texto copiado LITERAL de concept-sediment/graph/humandato_queries.py:
    # no re-redactar — convergen en fuente unica (tabla vcm_directive).
    # Re-sincronizado 2026-12-17 (CodeMCP): el min_weight de "name es
    # identificador" habia vuelto a driftear a 2.0 aqui contra 1.0 del gemelo
    # Django (bajado el 2026-07-14 al re-sedimentarse como principle). Re-
    # literalizado a 1.0. Guard: test_vcm_fallback_sync.py.
    {
        "name": "name es identificador",
        "scope": "global",
        "category": "concept_sediment",
        "severity": "high",
        "directive": (
            "YAML de cierre: 'name' es IDENTIFICADOR corto (<=200 chars), NO "
            "descripcion -- el detalle largo va en 'notes'. Relaciones: usar "
            "solo tipos del enum canonico o aliases conocidos (el sistema mapea "
            "sinonimos via RelationAlias); 'related' exige notes per-relation. "
            "Validar con 'python manage.py lint_sessions <yaml>' ANTES de cerrar."
        ),
        "min_weight": 1.0,
        "failure_history": (
            "name>200 reventaba extract_concepts (StringDataRightTruncation): "
            "3 YAMLs seguidos 2026-06-05/06. min_weight fue 2.0 (banda protegida) "
            "mientras la directiva vivia como `event` y el decay se la comia: el "
            "umbral alto era una defensa CONTRA el decay. Bajado a 1.0 el "
            "2026-07-14 (colapso Guardian) porque la directiva se re-sedimento "
            "como `principle` (knowledge/name-es-identificador.yaml) y un "
            "principio NO decae: la defensa ya no la compra el umbral, la da el "
            "tipo del concepto. La alternativa -- fabricar ocurrencias hasta "
            "empujar el peso a 2.0 -- seria inventar menciones para satisfacer un "
            "medidor de menciones (el proxy defectuoso del ADR-001)."
        ),
    },
    {
        "name": "veredicto adjudicado",
        "scope": "global",
        "category": "concept_sediment",
        "severity": "critical",
        "directive": (
            "Alerta del Humandato (fracturas / aristas pending) NO se re-analiza. "
            "El veredicto ya existe: masa critica 3/2 inalcanzable (consiliencia "
            "cross-agente = 0), cosechar por eje-2 (gloss), y cablear alias con "
            "repair_discards ANTES de harvest --promote (su guard es slug-exacto, "
            "no detecta sinonimia). Leer el veredicto y EJECUTAR, no re-derivar."
        ),
        "min_weight": 1.0,
        "failure_history": (
            "5 re-derivaciones del mismo analisis con las mismas herramientas y la "
            "misma conclusion: S74-S75 (2026-04-05), 2026-04-17, 2026-06-22, "
            "2026-07-05, 2026-07-09. Ninguna sedimentada como principle -- las 5 "
            "quedaron como event, decayeron a dormant, y hoy son ellas mismas parte "
            "de las fracturas que la alerta reporta."
        ),
    },
    # ════════════════════════════════════════════════════════════════
    # VACUNAS PROJECT-SPECIFIC: aplican solo a proyectos declarados
    # ════════════════════════════════════════════════════════════════
    {
        "name": "YAML",
        "scope": "project_specific",
        "applicable_projects": ["concept-sediment"],
        "category": "concept_sediment",
        "severity": "critical",
        "directive": (
            "Cierre sesion: (1) generar YAML, (2) Write tool, "
            "(3) verificar ls -la, (4) confirmar a Guardian. "
            "Evidencia fisica obligatoria."
        ),
        "min_weight": 0.7,
        "failure_history": "S060: 0 YAML. S061: sin archivo. S063: confabulacion.",
    },
    {
        "name": "catalogo",
        "scope": "project_specific",
        "applicable_projects": ["inducop"],
        "category": "css_design",
        "severity": "medium",
        "directive": (
            "Usar SIEMPRE catalogo de componentes con "
            "prefijos at-/mo-/or-. NUNCA duplicar."
        ),
        "min_weight": 0.3,
        "failure_history": "Documentada en sistema de diseno.",
    },
]


# Vigencia = revoked_at IS NULL. La tabla NO tiene flag is_active: revocar una
# vacuna anexa fecha + razon y conserva la fila (misma doctrina que el evento
# `revision` en WORM: anexar, no mutar).
VCM_LOAD_SQL = """
SELECT
    name,
    scope,
    applicable_projects,
    category,
    severity,
    directive,
    min_weight,
    failure_history
FROM graph_vcmdirective
WHERE revoked_at IS NULL
ORDER BY name
"""


def load_vcm_directives(session=None) -> tuple[list[dict], str]:
    """Carga las directivas VCM desde la fuente unica (Postgres compartido).

    Fuente: tabla `graph_vcmdirective` (dominio Django/CodeCS, la siembra el
    repo concept-sediment). Este modulo solo LEE.

    Fallback: si la tabla no existe o la consulta falla (deploy fuera de orden,
    BD sin migrar), devuelve la constante local y lo DECLARA en el valor de
    retorno — un fallback silencioso volveria a ser el gemelo, ahora invisible.

    Args:
        session: sesion SQLAlchemy existente. Si None, abre y cierra la suya.
            Inyectarla permite leer dentro de una transaccion abierta (lo usa el
            contrafactual del test: insertar -> ver ladrar -> rollback, sin
            escribir en la tabla de produccion).

    Returns:
        (directivas, fuente) donde fuente es 'db' o 'fallback'
    """
    own_session = session is None
    if own_session:
        session = get_session()
    try:
        rows = session.execute(text(VCM_LOAD_SQL)).fetchall()
    except SQLAlchemyError as exc:
        logger.warning(
            "[VCM] graph_vcmdirective no disponible (%s). "
            "Usando constante local VCM_DIRECTIVES_FALLBACK (%d directivas). "
            "Las vacunas pueden estar desactualizadas respecto de la tabla.",
            exc.__class__.__name__,
            len(VCM_DIRECTIVES_FALLBACK),
        )
        return VCM_DIRECTIVES_FALLBACK, "fallback"
    finally:
        if own_session:
            session.close()

    if not rows:
        logger.warning(
            "[VCM] graph_vcmdirective existe pero esta vacia. "
            "Usando constante local (%d directivas).",
            len(VCM_DIRECTIVES_FALLBACK),
        )
        return VCM_DIRECTIVES_FALLBACK, "fallback"

    directivas = [
        {
            "name": r.name,
            "scope": r.scope,
            "applicable_projects": list(r.applicable_projects or []),
            "category": r.category,
            "severity": r.severity,
            "directive": r.directive,
            "min_weight": r.min_weight,
            "failure_history": r.failure_history,
        }
        for r in rows
    ]
    return directivas, "db"


# ════════════════════════════════════════════════════════════════
# FRACTURAS: conceptos debilitados con dependientes activos
# ════════════════════════════════════════════════════════════════

FRACTURES_SQL = """
SELECT
    c.id AS concept_id,
    c.name AS concept_name,
    c.status AS concept_status,
    c.weight AS concept_weight,
    c.type AS concept_type,
    c.last_seen_at,
    dep.id AS dependent_id,
    dep.name AS dependent_name,
    dep.weight AS dependent_weight,
    cr.relation_type,
    ARRAY_AGG(DISTINCT d.slug) FILTER (WHERE d.slug IS NOT NULL) AS concept_domains,
    ARRAY_AGG(DISTINCT dd.slug) FILTER (WHERE dd.slug IS NOT NULL) AS dependent_domains
FROM graph_concept c
JOIN graph_conceptrelation cr ON cr.target_id = c.id
JOIN graph_concept dep ON dep.id = cr.source_id
LEFT JOIN graph_concept_domains cd ON cd.concept_id = c.id
LEFT JOIN graph_domain d ON d.id = cd.domain_id
LEFT JOIN graph_concept_domains cdd ON cdd.concept_id = dep.id
LEFT JOIN graph_domain dd ON dd.id = cdd.domain_id
WHERE c.status IN ('dormant', 'archived')
  AND cr.relation_type = 'depends_on'
  AND dep.status = 'active'
GROUP BY c.id, dep.id, cr.relation_type
ORDER BY c.weight DESC, dep.weight DESC
"""


def get_fractures(project: Optional[str] = None) -> list[dict]:
    """Detecta fracturas: conceptos debilitados con dependientes activos."""
    session = get_session()
    try:
        sql = FRACTURES_SQL
        params = {}

        if project:
            sql = sql.replace(
                "WHERE c.status",
                "WHERE :project = ANY(c.projects) AND c.status"
            )
            params["project"] = project

        rows = session.execute(text(sql), params).fetchall()

        # Agrupar por concepto
        fracturas = {}
        for row in rows:
            cid = row.concept_id
            if cid not in fracturas:
                fracturas[cid] = {
                    "concept_id": cid,
                    "concept": row.concept_name,
                    "status": row.concept_status,
                    "weight": round(row.concept_weight, 1),
                    "type": row.concept_type,
                    "domains": row.concept_domains or [],
                    "last_seen": (
                        row.last_seen_at.strftime("%Y-%m-%d")
                        if row.last_seen_at else "unknown"
                    ),
                    "active_dependents": [],
                }

            # Calcular shared domains
            concept_domains = set(row.concept_domains or [])
            dependent_domains = set(row.dependent_domains or [])
            shared = list(concept_domains & dependent_domains)

            if shared:
                fracturas[cid]["active_dependents"].append({
                    "name": row.dependent_name,
                    "weight": round(row.dependent_weight, 1),
                    "shared_domains": shared,
                })

        # Filtrar conceptos sin dependientes con dominios compartidos
        result = [f for f in fracturas.values() if f["active_dependents"]]
        result.sort(key=lambda a: len(a["active_dependents"]), reverse=True)
        return result

    finally:
        session.close()


# ════════════════════════════════════════════════════════════════
# VACUNAS FALTANTES: directivas sin representación en el grafo
# ════════════════════════════════════════════════════════════════

VACCINES_CHECK_SQL = """
SELECT
    c.name,
    c.weight,
    c.status
FROM graph_concept c
WHERE c.name ILIKE :pattern
  AND c.status = 'active'
ORDER BY c.weight DESC
LIMIT 1
"""

# Una vacuna sin concepto ACTIVE puede estar en dos situaciones muy distintas:
# nunca se sedimento, o se sedimento y DECAYO. El check exige active, asi que
# las dos daban el mismo veredicto ("Sin representacion en el grafo") — y para
# la segunda eso es falso: hay representacion, esta dormida. Este SQL las separa.
VACCINES_DECAYED_SQL = """
SELECT
    c.name,
    c.weight,
    c.status
FROM graph_concept c
WHERE c.name ILIKE :pattern
  AND c.status IN ('dormant', 'archived')
ORDER BY c.weight DESC
LIMIT 1
"""


def get_missing_vaccines(project: Optional[str] = None, session=None) -> list[dict]:
    """Detecta vacunas faltantes: directivas VCM sin representación suficiente.

    Las directivas se leen de la fuente unica (tabla graph_vcmdirective), con
    fallback declarado a la constante local — ver load_vcm_directives().

    Vacunas globales: buscan en TODO el grafo (project-agnostic).
    Vacunas project-specific: solo verifican en proyectos aplicables.

    Args:
        project: filtrar por proyecto
        session: sesion existente (ver load_vcm_directives). Si None, abre la suya.
    """
    own_session = session is None
    if own_session:
        session = get_session()

    directivas, _fuente = load_vcm_directives(session=session)

    def _mejor_concepto(base_sql: str, pattern: str, targets: Optional[list]):
        """Mejor concepto (mayor weight) que matchea el patron.

        targets=None -> busqueda global, sin filtro de proyecto.
        targets=[...] -> restringe a esos proyectos (c.projects).
        """
        if targets is None:
            return session.execute(
                text(base_sql), {"pattern": pattern}
            ).fetchone()

        sql = base_sql.replace(
            "WHERE c.name",
            "WHERE :project = ANY(c.projects) AND c.name"
        )
        found = [
            r for r in (
                session.execute(
                    text(sql), {"pattern": pattern, "project": t}
                ).fetchone()
                for t in targets
            ) if r
        ]
        return max(found, key=lambda r: r.weight) if found else None

    try:
        missing = []

        for vcm in directivas:
            pattern = f"%{vcm['name']}%"

            # Determinar scope (default: global para retrocompatibilidad)
            scope = vcm.get("scope", "global")

            # PROJECT-SPECIFIC: verificar si aplica al proyecto consultado
            if scope == "project_specific":
                applicable = vcm.get("applicable_projects", [])

                if project:
                    if project not in applicable:
                        # Skip - esta vacuna no aplica a este proyecto
                        continue
                    targets = [project]
                else:
                    # Consulta sin proyecto: evaluar contra los proyectos
                    # aplicables de la vacuna. Pasar project=None al filtro
                    # produce NULL = ANY(c.projects) -> NULL -> cero filas, y
                    # TODA vacuna project_specific ladraria como faltante.
                    if not applicable:
                        continue
                    targets = applicable

            # GLOBAL: buscar en TODO el grafo (sin filtro de proyecto)
            else:
                targets = None

            row = _mejor_concepto(VACCINES_CHECK_SQL, pattern, targets)

            # Si existe concepto con peso suficiente, no es vacuna faltante
            if row and row.weight >= vcm["min_weight"]:
                continue

            entry = {
                "category": vcm["category"],
                "severity": vcm["severity"],
                "directive": vcm["directive"],
                "failure_history": vcm["failure_history"],
            }

            if row:
                # Hay concepto activo, pero no pesa lo suficiente.
                entry["found_concept"] = row.name
                entry["found_weight"] = round(row.weight, 1)
                entry["found_status"] = row.status
                entry["reason"] = (
                    f"Peso insuficiente: {row.weight:.1f} < {vcm['min_weight']}"
                )
            else:
                # Sin concepto ACTIVE. Antes se reportaba siempre "Sin
                # representacion en el grafo", y para un concepto que decayo eso
                # era FALSO: si hay representacion, esta dormida. Son dos estados
                # distintos y piden acciones distintas — sedimentar de cero vs.
                # reconsolidar (o revisar si el decay lo esta comiendo).
                decayed = _mejor_concepto(VACCINES_DECAYED_SQL, pattern, targets)

                if decayed:
                    entry["found_concept"] = decayed.name
                    entry["found_weight"] = round(decayed.weight, 1)
                    entry["found_status"] = decayed.status
                    entry["reason"] = (
                        f"Representacion decaida: '{decayed.name}' esta "
                        f"{decayed.status} (w{decayed.weight:.1f}); el check "
                        f"exige status=active. No falta sedimentar: falta "
                        f"reconsolidar."
                    )
                else:
                    entry["found_concept"] = None
                    entry["found_weight"] = 0.0
                    entry["found_status"] = None
                    entry["reason"] = "Sin representacion en el grafo"

            missing.append(entry)

        severity_order = {"critical": 0, "high": 1, "medium": 2}
        missing.sort(key=lambda m: severity_order.get(m["severity"], 9))
        return missing

    finally:
        if own_session:
            session.close()


# ════════════════════════════════════════════════════════════════
# CONCEPTOS SIN DOMINIOS: activos que no decaen (deuda de higiene) — V3
# ════════════════════════════════════════════════════════════════

# canonical def: HANDOFF CodeCS 2026-09-16 §1, no driftear.
# "Sin dominios" = SIN ninguna fila en graph_concept_domains (no es "dominio
# faltante": esos se auto-crean). La AUTORIDAD de la definicion es CodeCS
# (graph/management/commands/domain_health.py); este SQL es su espejo puro.
# Un concepto sin dominios NO decae nunca -> se acumula en silencio.
NO_DOMAINS_SQL = """
SELECT
    c.id, c.name, c.type, c.status, c.weight, c.last_seen_at
FROM graph_concept c
LEFT JOIN graph_concept_domains cd ON cd.concept_id = c.id
WHERE cd.concept_id IS NULL
  AND c.status = 'active'
ORDER BY c.weight DESC, c.name
"""


def get_concepts_no_domains(project: Optional[str] = None) -> list[dict]:
    """Conceptos activos sin ningun dominio (V3, HANDOFF CodeCS 2026-09-16).

    Shape de salida = SSoT del contrato (zero_domain_concepts de
    `domain_health --json`): lista de {id, name, type, status, weight,
    last_seen}. Si cambia el shape, se coordina con CodeCS (anti-gemelo).

    project=None -> barrido completo sin filtro (consistente con el resto de
    alertas). project="x" -> agrega `:project = ANY(c.projects)`, mismo patron
    que get_fractures.
    """
    session = get_session()
    try:
        sql = NO_DOMAINS_SQL
        params = {}
        if project:
            sql = sql.replace(
                "WHERE cd.concept_id IS NULL",
                "WHERE cd.concept_id IS NULL AND :project = ANY(c.projects)",
            )
            params["project"] = project

        rows = session.execute(text(sql), params).fetchall()
        return [
            {
                "id": str(r.id),
                "name": r.name,
                "type": r.type,
                "status": r.status,
                "weight": round(r.weight, 1),
                "last_seen": (
                    r.last_seen_at.strftime("%Y-%m-%d")
                    if r.last_seen_at else None
                ),
            }
            for r in rows
        ]
    finally:
        session.close()


# ════════════════════════════════════════════════════════════════
# FUNCIÓN PRINCIPAL: get_all_alerts
# ════════════════════════════════════════════════════════════════

# ════════════════════════════════════════════════════════════════
# SISTEMA INMUNOLÓGICO ACTIVO: Severidad + Auto-reparación
# Implementado: 2026-03-28 (S65)
# ════════════════════════════════════════════════════════════════

REPAIR_CHECK_SQL = """
SELECT COUNT(*) as count
FROM graph_conceptrelation cr
JOIN graph_concept source ON source.id = cr.source_id
WHERE cr.target_id = :concept_id
  AND source.status = 'active'
  AND cr.relation_type IN ('refines', 'resolves', 'instance_of', 'supersedes')
"""


def _fractura_reparada(concept_id: int, session=None) -> bool:
    """
    Una fractura se considera reparada si existe un concepto activo
    que tiene relación refines/resolves/instance_of hacia el concepto
    debilitado. Eso significa que el eslabón genealógico existe.

    Args:
        concept_id: ID del concepto debilitado
        session: sesión SQLAlchemy existente. Si None, abre una nueva
            (compatibilidad). En llamadas en loop, pasar la sesión
            del caller para evitar N+1.

    Returns:
        bool: True si existe eslabón genealógico reparador
    """
    own_session = session is None
    if own_session:
        session = get_session()
    try:
        result = session.execute(
            text(REPAIR_CHECK_SQL),
            {"concept_id": concept_id}
        ).fetchone()
        if not result:
            return False
        return result.count > 0
    finally:
        if own_session:
            session.close()


def _calcular_severidad(fractura_dict: dict) -> str:
    """
    Clasifica severidad de una fractura.

    Criterios:
    - CRITICA: Concepto debilitado con weight > 1.0, O dependientes
      activos con weight > 1.0 (alta consolidación antes de decaer)
    - MODERADA: Concepto debilitado con dependientes activos
      de weight <= 1.0. Señala evolución no documentada.
    - BAJA: Dependiente con weight bajo (puede ser falso positivo
      o feature reciente)

    Args:
        fractura_dict: Dict con información de fractura

    Returns:
        str: 'critica', 'moderada', o 'baja'
    """
    dependientes = fractura_dict["active_dependents"]
    concept_weight = fractura_dict["weight"]

    # Peso máximo entre dependientes activos
    max_dep_weight = max(
        (d["weight"] for d in dependientes),
        default=0
    )

    # Concepto altamente consolidado que decayó
    if concept_weight > 1.0 or max_dep_weight > 1.0:
        return 'critica'

    # Dependiente con pocas ocurrencias = posible falso positivo
    if max_dep_weight <= 0.5:
        return 'baja'

    return 'moderada'


def get_all_alerts(project: Optional[str] = None) -> dict:
    """Retorna todas las alertas del sistema inmunológico con
    clasificación por severidad y auto-filtrado de fracturas reparadas.

    EXTENSIÓN C2d (F47): incluye sección "relation_discards" con aristas
    pending de RelationDiscard (tipos inválidos + targets no encontrados).

    Args:
        project: filtrar por proyecto (ej: "inducop")

    Returns:
        dict con fractures (clasificadas por severidad),
        missing_vaccines, relation_discards (C2d), summary
    """
    from discard_queries import get_discards_summary

    fractures_raw = get_fractures(project)
    vaccines = get_missing_vaccines(project)
    discards = get_discards_summary(project)
    no_domains = get_concepts_no_domains(project)  # V3

    # Clasificar fracturas por severidad y filtrar reparadas
    criticas = []
    moderadas = []
    bajas = []

    session = get_session()
    try:
        for fractura in fractures_raw:
            # Si fractura está reparada, no reportarla
            if _fractura_reparada(fractura["concept_id"], session=session):
                continue

            # Clasificar por severidad
            severidad = _calcular_severidad(fractura)

            if severidad == 'critica':
                criticas.append(fractura)
            elif severidad == 'moderada':
                moderadas.append(fractura)
            else:
                bajas.append(fractura)

    finally:
        session.close()

    # Calcular conteos
    total_fractures = len(criticas) + len(moderadas) + len(bajas)
    critical_alerts = (
        len(criticas)
        + len([v for v in vaccines if v["severity"] == "critical"])
    )

    # Determinar status
    if len(criticas) >= 5:
        status = "critical"
    elif len(criticas) >= 3:
        status = "warning"
    elif critical_alerts == 0:
        status = "stable"
    else:
        status = "vulnerable"

    return {
        "fractures": {
            "criticas": criticas,
            "moderadas": moderadas,
            "bajas": bajas,
            "total": total_fractures,
        },
        "missing_vaccines": vaccines,
        "relation_discards": discards,  # C2d extension
        "concepts_no_domains": no_domains,  # V3: lista (SSoT domain_health)
        "summary": {
            "fractures_count": total_fractures,
            "fractures_criticas": len(criticas),
            "fractures_moderadas": len(moderadas),
            "fractures_bajas": len(bajas),
            "missing_vaccines_count": len(vaccines),
            "concepts_no_domains_count": len(no_domains),  # V3
            "critical_alerts": critical_alerts,
            "status": status,
        },
    }
