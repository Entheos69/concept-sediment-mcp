"""
Probe de BD (paso-3) para /argos/v1/mesa_pending (d1) -- NO es pytest offline.

Por que existe: test_mesa_pending.py monkeypatchea get_pending_proposals, asi que
NUNCA ejecuta el SQL real (JOIN a graph_mesamembership, EXISTS, array_agg,
derivacion de `confirmed`). Este script corre ese SQL de VERDAD y ladra si no
compila/ejecuta o si la derivacion confirmed true/false se rompe.

SEGURO EN PROD: la Parte A es read-only (SELECT sobre datos comiteados). La Parte
B inserta dos propuestas de prueba y corre el SELECT dentro de UNA transaccion que
termina en ROLLBACK -> cero escritura durable. Reusa UPSERT_SQL / _upsert_params /
_PENDING_SELECT / _NOT_CONFIRMED_CLAUSE del modulo: es EXACTAMENTE el SQL de prod.

Uso (el caller debe tener DATABASE_URL en el entorno; `set -a; . ./.env`):
    "$CLAUDE_PROJECT_PY" probe_mesa_pending_db.py
Correr ANTES de cada push que toque get_pending_proposals / _PENDING_SELECT.
Si DATABASE_URL no esta, SKIP.
"""
import os
import sys

from sqlalchemy import text

from db import get_session
from mesa_ingest_queries import (
    UPSERT_SQL,
    _PENDING_SELECT,
    _NOT_CONFIRMED_CLAUSE,
    _upsert_params,
    get_pending_proposals,
)

E_CONF = "__probe_pending_confirmed__"
E_OPEN = "__probe_pending_open__"
BOGUS_SESSION = "__probe_session_sin_tatuaje_zzz__"


def _fail(msg):
    print(f"[FAIL] {msg}")
    sys.exit(1)


def main():
    if not os.environ.get("DATABASE_URL"):
        print("[SKIP] DATABASE_URL no esta en el entorno; probe de BD omitido.")
        return 0

    # ── Parte A: el SQL real ejecuta sobre datos comiteados (read-only) ──
    # Prueba anti-regresion: JOIN/EXISTS/array_agg compilan contra el esquema real.
    try:
        out = get_pending_proposals(project=None, include_confirmed=True, limit=5)
    except Exception as e:  # noqa: BLE001
        _fail(f"get_pending_proposals tiro excepcion (columna/JOIN mal?): {type(e).__name__}: {e}")
    if set(out.keys()) != {"proposals", "summary"} or \
       set(out["summary"].keys()) != {"returned", "open", "confirmed"}:
        _fail(f"forma inesperada de get_pending_proposals: {out}")
    print(f"[OK] SQL real de d1 ejecuta (proposals={out['summary']['returned']} comiteadas hoy)")

    # ── Parte B: derivacion confirmed true/false, en tx con ROLLBACK ──
    session = get_session()
    try:
        # Una sesion REAL que ya fue tatuada (tiene memberships) -> debe dar confirmed.
        tattooed = session.execute(text(
            "SELECT tattooed_by_session FROM graph_mesamembership "
            "WHERE tattooed_by_session IS NOT NULL LIMIT 1"
        )).scalar()
        if not tattooed:
            print("[SKIP] no hay memberships tatuadas; solo se verifico la Parte A.")
            return 0

        # Inserta dos propuestas pending de prueba (se revierten con el rollback):
        #  - E_CONF con session_id = una sesion REAL tatuada -> confirmed True.
        #  - E_OPEN con session_id inexistente -> confirmed False (cola abierta).
        for emit_id, sid in ((E_CONF, tattooed), (E_OPEN, BOGUS_SESSION)):
            params = _upsert_params(
                emit_id=emit_id, concepts=["probe"], raw={"emit_id": emit_id},
                ts=None, session_id=sid, project="probe",
                author_human=None, author_ia=None, mesa_propuesta=None,
                accion=None,
            )
            session.execute(text(UPSERT_SQL), params)

        ids = [E_CONF, E_OPEN]

        # B1: include_confirmed (base, sin clausula NOT_CONFIRMED) -> ambas, anotadas.
        sql_all = _PENDING_SELECT + " AND p.emit_id = ANY(:ids) ORDER BY p.emit_id"
        rows = {r["emit_id"]: r for r in
                session.execute(text(sql_all), {"ids": ids}).mappings().fetchall()}
        if set(rows) != set(ids):
            _fail(f"B1 esperaba ambas propuestas, trajo {set(rows)}")
        if rows[E_CONF]["confirmed"] is not True:
            _fail(f"B1: la propuesta de sesion tatuada {tattooed!r} debio dar confirmed=True: {dict(rows[E_CONF])}")
        if (rows[E_CONF]["tattooed_concepts"] or 0) < 1 or not rows[E_CONF]["landed_mesas"]:
            _fail(f"B1: confirmed debio traer tattooed_concepts>0 y landed_mesas: {dict(rows[E_CONF])}")
        if rows[E_OPEN]["confirmed"] is not False:
            _fail(f"B1: la propuesta de sesion sin tatuaje debio dar confirmed=False: {dict(rows[E_OPEN])}")
        print(f"[OK] derivacion confirmed real: sesion tatuada->True (mesas {list(rows[E_CONF]['landed_mesas'])}), sesion limpia->False")

        # B2: cola ABIERTA (con NOT_CONFIRMED) -> solo la sin-tatuaje.
        sql_open = _PENDING_SELECT + " AND p.emit_id = ANY(:ids)" + _NOT_CONFIRMED_CLAUSE + " ORDER BY p.emit_id"
        open_ids = {r["emit_id"] for r in
                    session.execute(text(sql_open), {"ids": ids}).mappings().fetchall()}
        if open_ids != {E_OPEN}:
            _fail(f"B2: la cola abierta debio excluir la confirmada; trajo {open_ids}")
        print("[OK] cola abierta (NOT_CONFIRMED) excluye la propuesta ya tatuada")

        print("\nprobe BD mesa_pending: OK (todo revertido por ROLLBACK, cero escritura durable)")
        return 0
    finally:
        session.rollback()
        session.close()


if __name__ == "__main__":
    sys.exit(main())
