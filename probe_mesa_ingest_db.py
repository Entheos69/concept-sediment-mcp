"""
Probe de BD (paso-3) para /argos/v1/mesa_ingest -- NO es pytest offline.

Por que existe: test_mesa_ingest.py monkeypatchea upsert_mesa_proposal, asi que
NUNCA ejecuta el SQL real del UPSERT. Esta es la misma brecha que dejo pasar un
`me.slug` inexistente hasta prod en F-b (verde-que-no-mide). Este script corre el
SQL de VERDAD (DDL de 002 + INSERT...ON CONFLICT + CAST JSONB + RETURNING xmax=0)
y ladra si no compila/ejecuta o si la idempotencia se rompe.

SEGURO EN PROD: todo corre dentro de UNA transaccion que termina en ROLLBACK ->
cero escritura durable (ni fila en mcp_mesa_proposal, ni tabla nueva si no existia,
ni entrada de audit -- no se llama al upsert de produccion, solo su SQL). Reusa
UPSERT_SQL / _migration_statements / _upsert_params: es EXACTAMENTE el SQL de prod.

Uso (el caller debe tener DATABASE_URL en el entorno; p.ej. `set -a; . ./.env`):
    "$CLAUDE_PROJECT_PY" probe_mesa_ingest_db.py
Correr ANTES de cada push que toque mesa_ingest_queries.py / 002_mesa_proposal.sql.
Si DATABASE_URL no esta, SKIP (no es fallo de build; es que no hay BD a la mano).
"""
import os
import sys

from sqlalchemy import text

from db import get_session
from mesa_ingest_queries import (
    UPSERT_SQL,
    _migration_statements,
    _upsert_params,
)

PROBE_EMIT_ID = "__probe_mesa_ingest_rollback__"


def _fail(msg):
    print(f"[FAIL] {msg}")
    sys.exit(1)


def main():
    if not os.environ.get("DATABASE_URL"):
        print("[SKIP] DATABASE_URL no esta en el entorno; probe de BD omitido.")
        return 0

    params = _upsert_params(
        emit_id=PROBE_EMIT_ID,
        concepts=["Concepto Probe Uno", "Concepto Probe Dos"],
        raw={"emit_id": PROBE_EMIT_ID, "concepts": ["Concepto Probe Uno"],
             "campo_futuro": {"x": 1}},
        ts="2026-12-31T08:50:00-06:00",
        session_id="probe-2026-12-31-000",
        project="probe",
        author_human="Guardian",
        author_ia="CodeMCP",
        mesa_propuesta={"resolucion": "ambigua", "mesa": None, "slug": None,
                        "score": 0.0, "candidatas": []},
        accion="requiere-aclaracion",
    )

    session = get_session()
    try:
        # DDL real de la migracion 002 (dentro de la tx; el rollback lo revierte
        # si la tabla no existia -> no crea schema durable antes del deploy).
        try:
            for stmt in _migration_statements():
                session.execute(text(stmt))
        except Exception as e:  # noqa: BLE001
            _fail(f"la DDL de 002_mesa_proposal.sql no ejecuto: {type(e).__name__}: {e}")

        # Alta: el UPSERT real debe ejecutar (CAST JSONB/TIMESTAMPTZ, RETURNING
        # xmax=0) y reportar inserted=True. Si hubiera una columna mal nombrada o
        # un CAST malo, aqui tira ProgrammingError (anti-regresion tipo me.slug).
        try:
            inserted1 = bool(session.execute(text(UPSERT_SQL), params).scalar())
        except Exception as e:  # noqa: BLE001
            _fail(f"el UPSERT real tiro excepcion en el alta: {type(e).__name__}: {e}")
        if inserted1 is not True:
            _fail(f"el alta debio reportar inserted=True, dio {inserted1!r}")
        print("[OK] UPSERT real ejecuta y reporta alta (inserted=True)")

        # Idempotencia: re-POST del MISMO emit_id -> inserted=False (reintento
        # desde-ledger seguro). Verifica el discriminante xmax=0 de verdad.
        try:
            inserted2 = bool(session.execute(text(UPSERT_SQL), params).scalar())
        except Exception as e:  # noqa: BLE001
            _fail(f"el UPSERT real tiro excepcion en el re-POST: {type(e).__name__}: {e}")
        if inserted2 is not False:
            _fail(f"el re-POST del mismo emit_id debio dar inserted=False, dio {inserted2!r}")
        print("[OK] idempotencia real por emit_id (re-POST -> inserted=False)")

        # Lectura dentro de la tx: una sola fila, estatus forzado a 'pending',
        # concepts_json preserva los 2 nombres (roundtrip JSONB).
        row = session.execute(text("""
            SELECT estatus,
                   jsonb_array_length(concepts_json) AS n_concepts,
                   project
            FROM mcp_mesa_proposal
            WHERE emit_id = :emit_id
        """), {"emit_id": PROBE_EMIT_ID}).fetchone()
        if row is None:
            _fail("la fila del probe no se encontro dentro de la tx")
        if row.estatus != "pending":
            _fail(f"estatus debio forzarse a 'pending', dio {row.estatus!r}")
        if row.n_concepts != 2:
            _fail(f"concepts_json debio tener 2 elementos, dio {row.n_concepts}")
        if row.project != "probe":
            _fail(f"project debio persistir 'probe', dio {row.project!r}")
        print("[OK] fila legible: estatus='pending', concepts_json roundtrip, project ok")

        count = session.execute(text(
            "SELECT COUNT(*) FROM mcp_mesa_proposal WHERE emit_id = :e"
        ), {"e": PROBE_EMIT_ID}).scalar()
        if count != 1:
            _fail(f"el upsert idempotente debio dejar 1 fila, hay {count}")
        print("[OK] una sola fila tras dos upserts (sin duplicado)")

        print("\nprobe BD mesa_ingest: OK (todo revertido por ROLLBACK, cero escritura durable)")
        return 0
    finally:
        # Garantia dura: nada de este probe queda en prod.
        session.rollback()
        session.close()


if __name__ == "__main__":
    sys.exit(main())
