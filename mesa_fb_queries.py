"""
Concept Sediment MCP — F-b: candado MTV-de-mesa (resolucion de etiqueta de mesa).

Backend read-only del endpoint /argos/v1/mesa_resolve (El Torno, superficie Argos).
Resuelve la etiqueta de mesa + los conceptos de un item contra las mesas VIVAS y
devuelve candidatas con score CRUDO de overlap + flag exact_match.

Jurisdiccion (ACUERDO CodeCS<->CodeMCP 2026-12-29): la REGLA y `tau` son spec de
CodeCS; ESTE endpoint es de CodeMCP y NO aplica tau ni emite `resolucion` -- solo
provee el dato. Argos aplica tau sobre el score crudo (continua/ambigua/nueva).

Anti-gemelo (verificado contra graph/models.py): la identidad canonica es el slug
que Django YA almaceno (Mesa.slug / Concept.slug = slugify(name), :145/:588). Este
runtime NO tiene Django, asi que NO reslugifica: el `etiqueta_slug` llega ya
normalizado por Argos (unico slugify, el de Django) y se compara contra la columna
`graph_mesa.slug` indexada; los conceptos del item se resuelven por NOMBRE EXACTO
contra graph_concept (se usa el slug almacenado, no se recalcula). Un segundo
normalizador aqui seria la trampa de los gemelos sobre la interfaz.

Regla (ACUERDO §3), prioridad descendente -- este backend solo computa el DATO:
  1. exact_match: slugify(etiqueta)==Mesa.slug -> candidata con score 1.0.
  2. overlap: |conceptos_item ∩ members(mesa)| / |conceptos_item|, members vivos.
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


def resolve_mesa_fb(etiqueta_slug: Optional[str], concept_names: list,
                    include_archived: bool = False) -> dict:
    """Resuelve etiqueta/conceptos de un item contra las mesas vivas.

    Args:
        etiqueta_slug: slug YA normalizado por Argos (slugify del label), o None.
                       El server valida que venga normalizado (fail-closed).
        concept_names: nombres exactos de los conceptos del item (emit §2).
        include_archived: si True incluye mesas y miembros archived (D8; default False).

    Returns:
        {
          "exact_match": bool,            # slugify(etiqueta)==Mesa.slug golpeo
          "etiqueta_slug": <str|None>,
          "scored_concepts": int,         # |conceptos distintos del item| (denominador)
          "candidatas": [ {"mesa": <name>, "slug": <slug>, "score": <float 0..1>} ],
        }
    NO aplica tau ni emite `resolucion` (jurisdiccion de Argos, ACUERDO §3).
    """
    statuses = list(LIVE_STATUSES) + (["archived"] if include_archived else [])
    # Denominador = conceptos DISTINTOS del item. Un concepto del item que no
    # existe en el grafo cuenta en el denominador y aporta 0 al numerador
    # (no es miembro de ninguna mesa) -> correcto, no infla el score.
    item_names = [n.strip() for n in (concept_names or []) if n and n.strip()]
    denom = len(set(item_names))

    session = get_session()
    try:
        exact_match = False
        exact_slug = None
        exact_name = None
        if etiqueta_slug:
            row = session.execute(text("""
                SELECT name, slug
                FROM graph_mesa
                WHERE slug = :slug AND status = ANY(:statuses)
                LIMIT 1
            """), {"slug": etiqueta_slug, "statuses": statuses}).fetchone()
            if row:
                exact_match = True
                exact_name = row.name
                exact_slug = row.slug

        candidatas = []
        if denom and item_names:
            # Overlap por mesa viva: conceptos del item (por nombre exacto,
            # resueltos a su concepto VIVO) que son miembros de la mesa. El slug
            # de la mesa sale de la columna almacenada (no se recalcula).
            rows = session.execute(text("""
                SELECT me.name AS mesa_name, me.slug AS mesa_slug,
                       COUNT(DISTINCT c.id) AS inter
                FROM graph_mesa me
                JOIN graph_mesamembership m ON m.mesa_id = me.id
                JOIN graph_concept c ON c.id = m.concept_id
                WHERE me.status = ANY(:statuses)
                  AND c.status = ANY(:statuses)
                  AND c.name = ANY(:names)
                GROUP BY me.id, me.name, me.slug
            """), {"statuses": statuses, "names": item_names}).fetchall()
            for r in rows:
                candidatas.append({
                    "mesa": r.mesa_name,
                    "slug": r.mesa_slug,
                    "score": round(r.inter / denom, 4),
                })

        # El exact-match es resolucion dura (identidad de nombre): score 1.0,
        # aunque el overlap de conceptos sea 0 (p.ej. mesa recien nombrada).
        if exact_match:
            found = next((c for c in candidatas if c["slug"] == exact_slug), None)
            if found:
                found["score"] = 1.0
            else:
                candidatas.append(
                    {"mesa": exact_name, "slug": exact_slug, "score": 1.0}
                )

        candidatas.sort(key=lambda c: -c["score"])
        return {
            "exact_match": exact_match,
            "etiqueta_slug": etiqueta_slug,
            "scored_concepts": denom,
            "candidatas": candidatas,
        }
    finally:
        session.close()
