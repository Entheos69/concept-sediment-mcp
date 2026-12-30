"""
Concept Sediment MCP — F-b: candado MTV-de-mesa (resolucion de etiqueta de mesa).

Backend read-only del endpoint /argos/v1/mesa_resolve (El Torno, superficie Argos).
Resuelve la etiqueta (NOMBRE) de mesa + los conceptos de un item contra las mesas
VIVAS y devuelve candidatas con score CRUDO de overlap + flag exact_match.

Jurisdiccion (ACUERDO CodeCS<->CodeMCP 2026-12-29, enmendado): la REGLA y `tau` son
spec de CodeCS; ESTE endpoint es de CodeMCP y NO aplica tau ni emite `resolucion` --
solo provee el dato. Argos aplica tau sobre el score crudo (continua/ambigua/nueva).

Anti-gemelo / Opcion B (verificado 2026-12-29 contra graph/models.py + BD prod): la
Mesa NO tiene slug (class Mesa :1159: identidad = `name`, CharField unique indexado;
el slug es de Domain). La unica normalizacion compartida es el `.strip()` de bordes
que aplica extract_concepts al sembrar (Mesa.objects.get_or_create(name=mesa.strip()),
sin lowercase ni slugify). Por eso la mesa se resuelve por IGUALDAD EXACTA de `name`
(strip de bordes), nunca por un slug reconstruido: reslugificar aqui seria el segundo
normalizador (gemelo) sobre la interfaz. Los conceptos del item se matchean por NOMBRE
case-insensitive (paridad con el iexact del extractor), para no subcontar por caja.

Regla (ACUERDO §3 enmendado), prioridad descendente -- este backend solo computa el DATO:
  1. exact_match: etiqueta(strip) == Mesa.name -> candidata con score 1.0.
  2. overlap: |conceptos_item ∩ members(mesa)| / |conceptos_item|, miembros vivos.
El umbral tau y la resolucion final los decide Argos, no este endpoint.
"""
import logging
from typing import Optional

from sqlalchemy import text

from db import get_session

logger = logging.getLogger(__name__)

# Mesas/miembros "vivos" (ACUERDO §3): active+dormant. include_archived (D8) suma
# 'archived' tanto a las mesas candidatas como a los conceptos miembro.
LIVE_STATUSES = ("active", "dormant")


def resolve_mesa_fb(etiqueta: Optional[str], concept_names: list,
                    include_archived: bool = False) -> dict:
    """Resuelve etiqueta(nombre)/conceptos de un item contra las mesas vivas.

    Args:
        etiqueta: NOMBRE de la mesa (el tatuaje `mesa:` crudo), o None. Se compara
                  por igualdad exacta contra graph_mesa.name tras `.strip()` de
                  bordes (la unica normalizacion compartida con el sembrado).
        concept_names: nombres de los conceptos del item (emit §2); match
                       case-insensitive contra graph_concept.name.
        include_archived: si True incluye mesas y miembros archived (D8; default False).

    Returns:
        {
          "exact_match": bool,            # etiqueta(strip)==Mesa.name golpeo
          "etiqueta": <str|None>,         # eco del nombre stripeado
          "scored_concepts": int,         # |conceptos distintos del item| (denominador)
          "candidatas": [ {"mesa": <name>, "score": <float 0..1>} ],
        }
    NO aplica tau ni emite `resolucion` (jurisdiccion de Argos, ACUERDO §3).
    """
    statuses = list(LIVE_STATUSES) + (["archived"] if include_archived else [])
    etiqueta = etiqueta.strip() if etiqueta else None

    # Denominador = conceptos DISTINTOS del item (case-insensitive, para no contar
    # dos veces la misma identidad por caja). Un concepto del item que no existe en
    # el grafo cuenta en el denominador y aporta 0 al numerador (no es miembro de
    # ninguna mesa) -> correcto, no infla el score.
    item_names_lower = [n.strip().lower() for n in (concept_names or []) if n and n.strip()]
    denom = len(set(item_names_lower))

    session = get_session()
    try:
        exact_match = False
        exact_name = None
        if etiqueta:
            row = session.execute(text("""
                SELECT name
                FROM graph_mesa
                WHERE name = :name AND status = ANY(:statuses)
                LIMIT 1
            """), {"name": etiqueta, "statuses": statuses}).fetchone()
            if row:
                exact_match = True
                exact_name = row.name

        candidatas = []
        if denom:
            # Overlap por mesa viva: conceptos del item (por nombre, case-insensitive)
            # que son miembros vivos de la mesa. La identidad de la mesa es su `name`.
            rows = session.execute(text("""
                SELECT me.name AS mesa_name,
                       COUNT(DISTINCT c.id) AS inter
                FROM graph_mesa me
                JOIN graph_mesamembership m ON m.mesa_id = me.id
                JOIN graph_concept c ON c.id = m.concept_id
                WHERE me.status = ANY(:statuses)
                  AND c.status = ANY(:statuses)
                  AND lower(c.name) = ANY(:names)
                GROUP BY me.id, me.name
            """), {"statuses": statuses,
                   "names": list(set(item_names_lower))}).fetchall()
            for r in rows:
                candidatas.append({
                    "mesa": r.mesa_name,
                    "score": round(r.inter / denom, 4),
                })

        # El exact-match es resolucion dura (identidad de nombre): score 1.0, aunque
        # el overlap de conceptos sea 0 (p.ej. mesa recien nombrada).
        if exact_match:
            found = next((c for c in candidatas if c["mesa"] == exact_name), None)
            if found:
                found["score"] = 1.0
            else:
                candidatas.append({"mesa": exact_name, "score": 1.0})

        candidatas.sort(key=lambda c: -c["score"])
        return {
            "exact_match": exact_match,
            "etiqueta": etiqueta,
            "scored_concepts": denom,
            "candidatas": candidatas,
        }
    finally:
        session.close()
