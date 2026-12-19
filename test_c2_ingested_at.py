"""
C2 (2026-12-18) — rebanada del `created_at`: cs_get_concept_graph y
cs_get_domain_summary exponen el tiempo de INGESTION junto al autoral, para no
confundir recencia de session_date con vigencia (el riesgo que C2 identifico al
mover el ancla del decay a ingestion).

Contrafactual deliberado: en cada caso session_date y la ingestion se fijan a
fechas DISTINTAS, y se exige que cada campo salga de su fuente. Si el codigo
colapsara ambos a session_date, estas aserciones ladran (no es un verde que no
mide: ver feedback_verde_que_no_mide).

Sin BD: se inyecta una sesion falsa que enruta por substring del SQL, asi se
prueba el COMPORTAMIENTO (no solo la presencia del texto).
"""
import datetime as dt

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
    """Enruta cada execute() a filas canned por substring del SQL (primer match)."""

    def __init__(self, routes):
        self.routes = routes
        self.closed = False

    def execute(self, stmt, params=None):
        sql = str(stmt)
        for sub, rows in self.routes:
            if sub in sql:
                return _Exec(rows)
        return _Exec([])

    def close(self):
        self.closed = True


def test_concept_graph_expone_ingested_at_distinto_del_autoral(monkeypatch):
    AUTORAL = dt.date(2026, 1, 1)
    INGEST = dt.datetime(2026, 12, 18, 9, 30, 0)
    assert AUTORAL.isoformat() != INGEST.isoformat()  # premisa del contrafactual

    concept = _Row(
        id="cid-1", name="X", type="event", status="active",
        description="d", weight=1.0,
        last_seen_at=dt.datetime(2026, 12, 18), domains_list=["dom"], projects=["p"],
    )
    occ = _Row(
        session_id="2026-01-01-001-A", session_date=AUTORAL,
        created_at=INGEST, depth="usage", project="p",
    )
    routes = [
        ("WHERE c.name ILIKE :pattern", [concept]),
        ("r.source_id = :cid", []),
        ("r.target_id = :cid", []),
        ("FROM graph_conceptoccurrence", [occ]),
    ]
    monkeypatch.setattr(queries, "get_session", lambda: _FakeSession(routes))

    data = queries.get_concept_with_relations("X", depth=1)
    occ_out = data["recent_occurrences"][0]

    # autoral intacto (no se rompe el contrato viejo)
    assert occ_out["date"] == "2026-01-01", occ_out
    # ingestion expuesto desde created_at, NO desde session_date
    assert occ_out["ingested_at"] == INGEST.isoformat(), occ_out
    # CONTRAFACTUAL: si el codigo usara session_date para ambos, esto falla
    assert occ_out["date"] != occ_out["ingested_at"], occ_out
    assert "ingested_at" in occ_out
    assert "dates_note" in data


def test_concept_graph_ingested_at_none_si_created_at_none(monkeypatch):
    # Defensivo: created_at es auto_now_add (no deberia faltar), pero el codigo
    # tolera None sin reventar el isoformat().
    concept = _Row(
        id="cid-1", name="X", type="event", status="active", description="",
        weight=1.0, last_seen_at=None, domains_list=[], projects=[],
    )
    occ = _Row(session_id="s", session_date=dt.date(2026, 1, 1),
               created_at=None, depth="mention", project="")
    routes = [
        ("WHERE c.name ILIKE :pattern", [concept]),
        ("r.source_id = :cid", []),
        ("r.target_id = :cid", []),
        ("FROM graph_conceptoccurrence", [occ]),
    ]
    monkeypatch.setattr(queries, "get_session", lambda: _FakeSession(routes))

    data = queries.get_concept_with_relations("X", depth=1)
    assert data["recent_occurrences"][0]["ingested_at"] is None


def test_domain_summary_expone_ingested_at_y_fallback(monkeypatch):
    AUTORAL = dt.date(2026, 2, 2)
    PROC = dt.datetime(2026, 12, 18, 10, 0, 0)
    FALLBACK_CREATED = dt.datetime(2026, 1, 6, 8, 0, 0)

    dom = _Row(id="d1", name="Dom", slug="dom", description="desc")
    # sesion con processed_at: ingested_at == processed_at
    sess = _Row(session_id="2026-02-02-001-A", session_date=AUTORAL,
                concepts_count=3, processed_at=PROC,
                created_at=dt.datetime(2026, 2, 3, 0, 0, 0))
    # sesion sin processed_at: ingested_at cae a created_at
    sess_fb = _Row(session_id="2026-01-05-001-A", session_date=dt.date(2026, 1, 5),
                   concepts_count=1, processed_at=None, created_at=FALLBACK_CREATED)
    routes = [
        ("id, name, slug, description", [dom]),
        ("GROUP BY c.type, c.status", []),
        ("c.status = 'active'", []),
        ("FROM graph_sessionlog", [sess, sess_fb]),
    ]
    monkeypatch.setattr(queries, "get_session", lambda: _FakeSession(routes))

    data = queries.get_domain_summary_data("dom")
    s0 = data["recent_sessions"][0]
    s1 = data["recent_sessions"][1]

    assert s0["date"] == "2026-02-02", s0
    # processed_at gana sobre created_at
    assert s0["ingested_at"] == PROC.isoformat(), s0
    # CONTRAFACTUAL: autoral != ingestion
    assert s0["date"] != s0["ingested_at"], s0
    # fallback: sin processed_at usa created_at
    assert s1["ingested_at"] == FALLBACK_CREATED.isoformat(), s1
    assert "recent_sessions_note" in data


if __name__ == "__main__":
    import sys
    sys.exit(__import__("pytest").main([__file__, "-v"]))
