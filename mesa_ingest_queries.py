"""
Concept Sediment MCP — Mesa Proposal ingest (valvula push-at-emit de Argos).

Backend de ESCRITURA del endpoint POST /argos/v1/mesa_ingest. Valvula SEPARADA
y de proposito unico (ACUERDO CodeCS<->CodeMCP 83aa8c3 §1/§2/§4):

  - Upsert SOLO a mcp_mesa_proposal, NUNCA graph_* (candado I1 estructural). El
    Torno sigue read-only; el unico write-de-Mesa real sigue siendo el flip.
  - mcp_mesa_proposal es PROYECCION derivada (D3), no fuente: la verdad es el
    git-ledger WORM de Argos (lado CodeCS). Esta tabla es el landing del emit.
  - Idempotente por emit_id (clave del ledger) -> el reintento-desde-ledger
    (re-POST de emits sin-ACK, ACUERDO §1) es seguro: UPSERT, nunca duplica.
  - Cada ingest (exito o fallo) deja entrada en mcp_audit_log en la MISMA
    transaccion (misma disciplina que write_queries.record_measurement).

Jurisdiccion (ACUERDO §2/§4): `pending` al ingest; `confirmed` lo DERIVA CodeMCP
de MesaMembership en d1 (rebanada siguiente), no esta valvula. El `estatus` que
mande Argos queda en raw_json; la columna estatus la fuerza el INSERT a 'pending'.
El `mesa_propuesta` se guarda como JSONB opaco (no se valida su `slug` interno:
la Mesa no tiene slug -- validarlo reintroduciria el gemelo sobre la interfaz).

FUENTE UNICA de SQL: UPSERT_SQL y _migration_statements() los comparten el
upsert de produccion y el probe de BD (probe_mesa_ingest_db.py), para que el
probe ejecute EXACTAMENTE el mismo SQL que corre en prod (anti verde-que-no-mide).
"""
import json
import logging
from pathlib import Path
from typing import Optional

from sqlalchemy import text

from db import get_session
from audit_queries import write_audit_entry

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
MIGRATION_FILE = "002_mesa_proposal.sql"

# Acciones validas del emit (ACUERDO §2). La validacion vive en el route; este
# modulo la re-expone como fuente unica para el test.
VALID_ACCIONES = {
    "nueva-sesion",
    "posible-duplicado",
    "refina-activo",
    "requiere-aclaracion",
}

# SQL del upsert idempotente. xmax = 0 en el RETURNING discrimina alta (True) de
# actualizacion (False). El DO UPDATE refresca contenido + updated_at pero NO
# toca `estatus`: un re-POST (reintento-desde-ledger) nunca revierte el ciclo de
# vida; `confirmed` lo deriva d1 de MesaMembership, no la valvula.
UPSERT_SQL = """
    INSERT INTO mcp_mesa_proposal
        (emit_id, ts, session_id, project, author_human, author_ia,
         concepts_json, mesa_propuesta_json, accion, estatus,
         raw_json, received_at, updated_at)
    VALUES
        (:emit_id, CAST(:ts AS TIMESTAMPTZ), :session_id, :project,
         :author_human, :author_ia,
         CAST(:concepts_json AS JSONB),
         CAST(:mesa_propuesta_json AS JSONB), :accion, 'pending',
         CAST(:raw_json AS JSONB), NOW(), NOW())
    ON CONFLICT (emit_id) DO UPDATE SET
        ts = EXCLUDED.ts,
        session_id = EXCLUDED.session_id,
        project = EXCLUDED.project,
        author_human = EXCLUDED.author_human,
        author_ia = EXCLUDED.author_ia,
        concepts_json = EXCLUDED.concepts_json,
        mesa_propuesta_json = EXCLUDED.mesa_propuesta_json,
        accion = EXCLUDED.accion,
        raw_json = EXCLUDED.raw_json,
        updated_at = NOW()
    RETURNING (xmax = 0) AS inserted
"""


def _migration_statements() -> list:
    """Statements DDL limpios de la migracion 002 (fuente unica init + probe).

    Strip de comentarios linea-por-linea ANTES de split(';') -- misma disciplina
    que init_audit_log_table (si no, el header '--' se come el CREATE TABLE).
    """
    sql_file = MIGRATIONS_DIR / MIGRATION_FILE
    if not sql_file.exists():
        raise FileNotFoundError(f"Migration file not found: {sql_file}")
    sql_content = sql_file.read_text(encoding="utf-8")
    cleaned_lines = []
    for line in sql_content.splitlines():
        comment_idx = line.find("--")
        if comment_idx >= 0:
            line = line[:comment_idx]
        cleaned_lines.append(line)
    sql_clean = "\n".join(cleaned_lines)
    return [s.strip() for s in sql_clean.split(";") if s.strip()]


def _upsert_params(
    emit_id: str,
    concepts: list,
    raw: dict,
    ts: Optional[str],
    session_id: Optional[str],
    project: Optional[str],
    author_human: Optional[str],
    author_ia: Optional[str],
    mesa_propuesta: Optional[dict],
    accion: Optional[str],
) -> dict:
    """Construye el dict de params de UPSERT_SQL (fuente unica upsert + probe)."""
    return {
        "emit_id": emit_id,
        "ts": ts,
        "session_id": session_id,
        "project": project,
        "author_human": author_human,
        "author_ia": author_ia,
        "concepts_json": json.dumps(concepts, ensure_ascii=False),
        "mesa_propuesta_json": (
            json.dumps(mesa_propuesta, ensure_ascii=False)
            if mesa_propuesta is not None else None
        ),
        "accion": accion,
        "raw_json": json.dumps(raw, ensure_ascii=False, default=str),
    }


def init_mesa_proposal_table() -> None:
    """Crea la tabla mcp_mesa_proposal si no existe (idempotente).

    Ejecutar al startup del MCP server antes de aceptar requests. Espeja la
    disciplina de init_audit_log_table.
    """
    session = get_session()
    try:
        for stmt in _migration_statements():
            session.execute(text(stmt))
        session.commit()
        logger.info("mcp_mesa_proposal table initialized (idempotent)")
    except Exception as e:
        session.rollback()
        logger.error("Failed to init mesa_proposal: %s", e)
        raise
    finally:
        session.close()


def upsert_mesa_proposal(
    emit_id: str,
    concepts: list,
    raw: dict,
    ts: Optional[str] = None,
    session_id: Optional[str] = None,
    project: Optional[str] = None,
    author_human: Optional[str] = None,
    author_ia: Optional[str] = None,
    mesa_propuesta: Optional[dict] = None,
    accion: Optional[str] = None,
    agent: str = "Argos",
) -> dict:
    """Upsert idempotente de una propuesta de mesa (emit de Argos).

    Transaccion atomica: UPSERT en mcp_mesa_proposal + INSERT audit log se
    commitean juntos. Si algo falla, rollback total y audit de error en sesion
    separada (misma disciplina que record_measurement).

    Args:
        emit_id: clave del ledger (sha256 hex). PRIMARY KEY -> idempotencia.
        concepts: nombres exactos de los conceptos del item (ya validado 1-50).
        raw: payload crudo recibido (se guarda intacto para forward-compat).
        ts/session_id/project/author_*/mesa_propuesta/accion: campos del emit (§2).
        agent: identidad del caller para el audit (default 'Argos').

    Returns:
        {"ok": True, "emit_id": <str>, "inserted": <bool>, "audit_id": <uuid str>}
        inserted=True si fue alta nueva; False si actualizo una existente.

    Raises:
        ValueError: emit_id vacio (defensa; el route ya valida antes).
    """
    if not emit_id or not emit_id.strip():
        raise ValueError("emit_id must be non-empty")

    audit_payload = {
        "emit_id": emit_id,
        "session_id": session_id,
        "project": project,
        "accion": accion,
        "n_concepts": len(concepts) if concepts else 0,
    }

    params = _upsert_params(
        emit_id, concepts, raw, ts, session_id, project,
        author_human, author_ia, mesa_propuesta, accion,
    )

    session = get_session()
    try:
        inserted = bool(session.execute(text(UPSERT_SQL), params).scalar())

        audit_payload["inserted"] = inserted
        audit_id = write_audit_entry(
            agent=agent,
            tool_name="mesa_ingest",
            payload=audit_payload,
            target_id=None,          # emit_id no es UUID; va en el payload
            target_table="mcp_mesa_proposal",
            success=True,
            session=session,
        )

        session.commit()
        logger.info(
            "Mesa proposal %s %s by %s",
            emit_id, "inserted" if inserted else "updated", agent,
        )
        return {
            "ok": True,
            "emit_id": emit_id,
            "inserted": inserted,
            "audit_id": str(audit_id),
        }

    except Exception as e:
        session.rollback()
        write_audit_entry(
            agent=agent,
            tool_name="mesa_ingest",
            payload=audit_payload,
            target_table="mcp_mesa_proposal",
            success=False,
            error_message=str(e),
        )
        logger.error("Failed to upsert mesa proposal %s: %s", emit_id, e)
        raise
    finally:
        session.close()


# ── d1: cola de propuestas pending + derivacion de `confirmed` (read-only) ──
# ACUERDO §4: "d1 endpoint read-only WHERE pending; deriva confirmed de
# MesaMembership". El `estatus` de la tabla se queda en 'pending' para siempre
# (la valvula nunca lo flipea); `confirmed` NO se almacena, se DERIVA en read-time:
# una propuesta esta confirmada cuando el flip tatuo su sesion en alguna mesa, i.e.
# EXISTS membership con tattooed_by_session = proposal.session_id (verificado: esa
# columna guarda el session_id con el mismo formato que el emit). Cero escritura:
# El Torno sigue read-only; la unica escritura del perimetro es la valvula de ingest.

# SELECT base; el EXISTS/COUNT/array_agg por sesion derivan confirmed + aterrizaje.
_PENDING_SELECT = """
    SELECT
        p.emit_id, p.ts, p.session_id, p.project, p.concepts_json,
        p.mesa_propuesta_json, p.accion, p.received_at, p.updated_at,
        EXISTS (
            SELECT 1 FROM graph_mesamembership mm
            WHERE mm.tattooed_by_session = p.session_id
        ) AS confirmed,
        (
            SELECT COUNT(*) FROM graph_mesamembership mm2
            WHERE mm2.tattooed_by_session = p.session_id
        ) AS tattooed_concepts,
        (
            SELECT array_agg(DISTINCT me.name)
            FROM graph_mesamembership mm3
            JOIN graph_mesa me ON me.id = mm3.mesa_id
            WHERE mm3.tattooed_by_session = p.session_id
        ) AS landed_mesas
    FROM mcp_mesa_proposal p
    WHERE p.estatus = 'pending'
"""

# Filtro de la cola ABIERTA: pending en tabla Y aun sin tatuar (no derivado-confirmed).
_NOT_CONFIRMED_CLAUSE = """
    AND NOT EXISTS (
        SELECT 1 FROM graph_mesamembership mmf
        WHERE mmf.tattooed_by_session = p.session_id
    )
"""


def get_pending_proposals(project: Optional[str] = None,
                          include_confirmed: bool = False,
                          limit: int = 50) -> dict:
    """Sirve las propuestas pending de la mesa + deriva `confirmed` (read-only).

    Args:
        project: filtra por prefijo de session_id ('{project}-%', patron de
                 cs_get_discards). None = todos los proyectos.
        include_confirmed: False (default) devuelve SOLO la cola abierta (pending
                 en tabla y aun sin tatuar). True devuelve todas las pending,
                 cada una anotada con `confirmed` y el aterrizaje.
        limit: 1-200, default 50.

    Returns:
        {
          "proposals": [ {emit_id, ts, session_id, project, concepts,
                          mesa_propuesta, accion, received_at, updated_at,
                          confirmed: bool, tattooed_concepts: int,
                          landed_mesas: [<name>, ...] } , ... ],
          "summary": {"returned": int, "open": int, "confirmed": int}
        }
    NO escribe: `confirmed` se deriva de graph_mesamembership.tattooed_by_session
    == session_id (el flip es el unico write de Mesa). Cola en orden FIFO
    (received_at ASC) para que el consumidor (d2) procese lo mas viejo primero.
    """
    sql = _PENDING_SELECT
    params = {}
    if project:
        sql += " AND p.session_id LIKE :project_prefix"
        params["project_prefix"] = f"{project}-%"
    if not include_confirmed:
        sql += _NOT_CONFIRMED_CLAUSE
    sql += " ORDER BY p.received_at ASC LIMIT :limit"
    params["limit"] = max(1, min(int(limit), 200))

    session = get_session()
    try:
        rows = session.execute(text(sql), params).mappings().fetchall()
        proposals = []
        n_confirmed = 0
        for r in rows:
            confirmed = bool(r["confirmed"])
            if confirmed:
                n_confirmed += 1
            proposals.append({
                "emit_id": r["emit_id"],
                "ts": r["ts"].isoformat() if r["ts"] else None,
                "session_id": r["session_id"],
                "project": r["project"],
                "concepts": r["concepts_json"],
                "mesa_propuesta": r["mesa_propuesta_json"],
                "accion": r["accion"],
                "received_at": r["received_at"].isoformat() if r["received_at"] else None,
                "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None,
                "confirmed": confirmed,
                "tattooed_concepts": int(r["tattooed_concepts"] or 0),
                "landed_mesas": list(r["landed_mesas"]) if r["landed_mesas"] else [],
            })
        return {
            "proposals": proposals,
            "summary": {
                "returned": len(proposals),
                "open": len(proposals) - n_confirmed,
                "confirmed": n_confirmed,
            },
        }
    finally:
        session.close()
