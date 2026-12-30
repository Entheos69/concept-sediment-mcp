"""
Probe de BD (paso-3) para F-b /argos/v1/mesa_resolve -- NO es pytest offline.

Por que existe: los tests de test_fb_mesa.py monkeypatchean resolve_mesa_fb, asi
que NUNCA ejecutan el SQL real. Por eso un `me.slug` inexistente paso verde hasta
produccion (503 UndefinedColumn, 2026-12-29). Este script corre el SQL de verdad
contra la BD y ladra si vuelve a romperse. Es read-only (solo SELECT).

Uso (el caller debe tener DATABASE_URL en el entorno; p.ej. `set -a; . ./.env`):
    "$CLAUDE_PROJECT_PY" probe_fb_mesa_db.py
Correr ANTES de cada push que toque mesa_fb_queries.py. Si DATABASE_URL no esta,
SKIP (no es un fallo de build; es que no hay BD a la mano).
"""
import os
import sys

from sqlalchemy import text

from db import get_session
from mesa_fb_queries import resolve_mesa_fb


def _fail(msg):
    print(f"[FAIL] {msg}")
    sys.exit(1)


def _check_shape(out, where):
    """Invariantes que debe cumplir toda respuesta del backend."""
    for k in ("exact_match", "etiqueta", "scored_concepts", "candidatas"):
        if k not in out:
            _fail(f"{where}: falta la clave '{k}' en {out}")
    if "resolucion" in out:
        _fail(f"{where}: el backend NO debe emitir 'resolucion' (cancha de Argos): {out}")
    for c in out["candidatas"]:
        if set(c.keys()) != {"mesa", "score"}:
            _fail(f"{where}: candidata con forma inesperada (esperaba mesa+score, sin slug): {c}")
        if not (0.0 <= c["score"] <= 1.0):
            _fail(f"{where}: score fuera de [0,1]: {c}")


def main():
    if not os.environ.get("DATABASE_URL"):
        print("[SKIP] DATABASE_URL no esta en el entorno; probe de BD omitido.")
        return 0

    # Caso 0 (el critico anti-regresion): el SQL de overlap EJECUTA sin UndefinedColumn,
    # aunque no haya match. Si me.slug volviera, esto tira ProgrammingError.
    try:
        out = resolve_mesa_fb(None, ["__concepto_que_no_existe_xyz__"], False)
    except Exception as e:  # noqa: BLE001
        _fail(f"el SQL de overlap tiro excepcion (regresion tipo me.slug?): {type(e).__name__}: {e}")
    _check_shape(out, "overlap-sin-match")
    if out["exact_match"] is not False or out["candidatas"]:
        _fail(f"overlap-sin-match debio dar exact_match False y candidatas vacio: {out}")
    print("[OK] overlap ejecuta el SQL real sin UndefinedColumn (anti-regresion me.slug)")

    # Buscar una mesa viva con miembros para probar exact_match + overlap reales.
    s = get_session()
    try:
        sample = s.execute(text("""
            SELECT me.name AS mesa, array_agg(c.name) AS concepts
            FROM graph_mesa me
            JOIN graph_mesamembership m ON m.mesa_id = me.id
            JOIN graph_concept c ON c.id = m.concept_id
            WHERE me.status IN ('active', 'dormant')
              AND c.status IN ('active', 'dormant')
            GROUP BY me.id, me.name
            LIMIT 1
        """)).fetchone()
    finally:
        s.close()

    if not sample:
        print("[SKIP] no hay mesa viva con miembros vivos; solo se verifico el caso anti-regresion.")
        print("\nprobe BD: OK (parcial)")
        return 0

    mesa_name = sample.mesa
    concepts = list(sample.concepts)[:3]
    print(f"[info] mesa de prueba: {mesa_name!r} con conceptos {concepts}")

    # Caso 1: exact_match por name (identidad dura) -> score 1.0 para esa mesa.
    out = resolve_mesa_fb(mesa_name, concepts, False)
    _check_shape(out, "exact-match")
    if out["exact_match"] is not True:
        _fail(f"exact_match debio ser True para el nombre exacto {mesa_name!r}: {out}")
    hit = next((c for c in out["candidatas"] if c["mesa"] == mesa_name), None)
    if hit is None or hit["score"] != 1.0:
        _fail(f"la mesa exacta debio aparecer con score 1.0: {out}")
    print("[OK] exact_match por name -> score 1.0")

    # Caso 2: solo overlap (sin etiqueta) -> esa mesa aparece con score en (0,1].
    out = resolve_mesa_fb(None, concepts, False)
    _check_shape(out, "overlap")
    hit = next((c for c in out["candidatas"] if c["mesa"] == mesa_name), None)
    if hit is None or not (0.0 < hit["score"] <= 1.0):
        _fail(f"overlap debio puntuar la mesa {mesa_name!r} en (0,1]: {out}")
    print(f"[OK] overlap real puntua la mesa ({hit['score']})")

    # Caso 3: nombre inexistente -> exact_match False, sin excepcion.
    out = resolve_mesa_fb("__mesa_que_no_existe_zzz__", concepts, False)
    _check_shape(out, "no-existe")
    if out["exact_match"] is not False:
        _fail(f"un nombre inexistente no debe dar exact_match: {out}")
    print("[OK] nombre inexistente -> exact_match False")

    print("\nprobe BD: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
