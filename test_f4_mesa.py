"""
F4 (2026-12-18) — rebanada de mesa en cs_get_session_context (grano A3).

Prueba el COMPORTAMIENTO sin BD: sesion falsa con router por substring del SQL +
params. Cubre:
  - modo 2 (table=): ficha completa, by_project active/dormant.
  - modo 1 (sin table): seccion 'tables' con ranking por solape (CONTRAFACTUAL:
    la mesa con mas solape rankea primero; ladra si el orden se invierte).
  - vacio: sin mesas, el markdown NO agrega la seccion -> output shadow-safe.
  - fail-safe: si la query de mesas revienta, el contexto core NO se rompe
    (degrada a tables=[] + aviso). Es el canal mas ancho del grafo.

Las tablas graph_mesa/graph_mesamembership estan vacias en prod al desplegar;
estos tests son la red mientras no hay datos reales.
"""
import datetime as dt
import json

import queries


class _Row:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _Exec:
    def __init__(self, rows):
        self._rows = list(rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class _FakeSession:
    """Router explicito: handler(sql, params) -> list[rows]."""

    def __init__(self, handler):
        self.handler = handler

    def execute(self, stmt, params=None):
        return _Exec(self.handler(str(stmt), params or {}))

    def close(self):
        pass


def _patch(monkeypatch, handler):
    monkeypatch.setattr(queries, "get_session", lambda: _FakeSession(handler))
    # _fetch_contested tiene su propio SQL; lo neutralizo (sin impugnaciones).
    monkeypatch.setattr(queries, "_fetch_contested", lambda session, ids: {})


def test_modo2_ficha_agrupa_by_project_active_dormant(monkeypatch):
    mesa = _Row(id="m1", name="Mesa Torno", status="active",
                tema="BFF read-only", ficha="## Donde lo dejamos\nlisto",
                last_activity=dt.datetime(2026, 12, 18, 10, 0))
    cierre = _Row(session_id="2026-12-17-001-X", session_date=dt.date(2026, 12, 17),
                  summary="cerramos el candado bearer")
    conceptos = [
        _Row(name="candado bearer", weight=2.0, status="active", projects=["inducop"]),
        _Row(name="idea vieja", weight=0.7, status="dormant", projects=["inducop"]),
        _Row(name="transversal", weight=1.0, status="active", projects=["inducop", "cs"]),
    ]

    def handler(sql, params):
        if "WHERE name = :name" in sql:
            return [mesa]
        if "FROM graph_sessionlog" in sql:
            return [cierre]
        if "SELECT c.name, c.weight, c.status, c.projects" in sql:
            return conceptos
        return []

    _patch(monkeypatch, handler)
    out = json.loads(queries.get_session_context_data(table="Mesa Torno", output_format="json"))
    ficha = out["ficha"]
    assert ficha["name"] == "Mesa Torno"
    assert ficha["tema"] == "BFF read-only"
    assert ficha["last_cierre"]["description"] == "cerramos el candado bearer"
    assert ficha["last_cierre"]["date"] == "2026-12-17"

    by_proj = {b["project"]: b for b in ficha["by_project"]}
    inducop = by_proj["inducop"]
    active_names = {a["name"] for a in inducop["active"]}
    dormant_names = {d["name"] for d in inducop["dormant"]}
    # CONTRAFACTUAL: active y dormant NO se mezclan
    assert "candado bearer" in active_names and "transversal" in active_names
    assert "idea vieja" in dormant_names
    assert "idea vieja" not in active_names
    # transversal (2 proyectos) aparece tambien en cs
    assert "transversal" in {a["name"] for a in by_proj["cs"]["active"]}


def test_modo2_mesa_no_encontrada(monkeypatch):
    def handler(sql, params):
        return []  # ni exacto ni ILIKE devuelven mesa

    _patch(monkeypatch, handler)
    out = json.loads(queries.get_session_context_data(table="noexiste", output_format="json"))
    assert "error" in out and "noexiste" in out["error"]


def test_modo1_tables_rankea_por_solape(monkeypatch):
    # mesaA solapa con el dominio pedido (d1); mesaB no. A debe rankear primero.
    mesaA = _Row(id="mA", name="Mesa A", status="active",
                 last_activity=dt.datetime(2026, 12, 10, 9, 0))
    mesaB = _Row(id="mB", name="Mesa B", status="active",
                 last_activity=dt.datetime(2026, 12, 18, 9, 0))  # B mas reciente
    conc_A = [_Row(status="active", projects=["inducop"], doms=["d1"])]  # solapa d1
    conc_B = [_Row(status="active", projects=["inducop"], doms=["otro"])]  # no solapa
    cierre = _Row(session_id="s", session_date=dt.date(2026, 12, 1), summary="x")

    def handler(sql, params):
        if "WHEN 'principle'" in sql:
            return []  # contexto core vacio
        if "status IN ('active', 'dormant')" in sql:
            return [mesaA, mesaB]
        if "ARRAY_AGG(DISTINCT d.slug)" in sql:
            return conc_A if params.get("mid") == "mA" else conc_B
        if "FROM graph_sessionlog" in sql:
            return [cierre]
        return []

    _patch(monkeypatch, handler)
    out = json.loads(queries.get_session_context_data(domains=["d1"], output_format="json"))
    tables = out["tables"]
    assert len(tables) == 2
    # CONTRAFACTUAL: aunque B es MAS reciente, A gana por solape.
    # Si el ranking se invirtiera (solo recencia), tables[0] seria "Mesa B" y esto ladra.
    assert tables[0]["name"] == "Mesa A", tables
    assert tables[0]["why"]["overlap_concepts"] == 1
    assert tables[1]["why"]["overlap_concepts"] == 0


def test_modo1_vacio_es_shadow_safe(monkeypatch):
    # Sin mesas, el markdown NO debe agregar la seccion (output identico al de hoy).
    def handler(sql, params):
        return []

    _patch(monkeypatch, handler)
    out = queries.get_session_context_data(domains=["d1"], output_format="markdown")
    assert "## Mesas retomables" not in out


def test_modo1_falla_de_mesas_no_rompe_el_core(monkeypatch):
    # Si _mesas_retomables revienta, el contexto core sigue y se avisa.
    def handler(sql, params):
        if "WHEN 'principle'" in sql:
            return []  # core vacio pero valido
        if "status IN ('active', 'dormant')" in sql:
            raise RuntimeError("boom en la query de mesas")
        return []

    _patch(monkeypatch, handler)
    out = queries.get_session_context_data(domains=["d1"], output_format="markdown")
    # No reventó (devolvió string) y avisó del degradado
    assert isinstance(out, str)
    assert "no se pudieron cargar las mesas retomables" in out


if __name__ == "__main__":
    import sys
    sys.exit(__import__("pytest").main([__file__, "-v"]))
