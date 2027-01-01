"""
Tests del endpoint POST /argos/v1/mesa_pending (d1: cola pending + confirmed derivado).

Contrato: ACUERDO 83aa8c3 §4 ("endpoint read-only WHERE pending; deriva confirmed
de MesaMembership"). Read-only: no escribe nada (El Torno sigue read-only).

Cubre SIN BD (se monkeypatchea server.get_pending_proposals):
  - Auth bearer propio de Argos: fail-closed (503), 401, aislamiento del Hub.
  - Body opcional: sin body usa defaults; validacion de project/include_confirmed/limit.
  - Contrafactual que MUERDE: por defecto include_confirmed=False (solo la cola abierta);
    el handler pasa los tres parametros al backend tal cual.
  - El endpoint devuelve el payload del backend sin tocarlo.

NOTA (verde-que-no-mide): estos tests NO ejecutan el SQL real (JOIN a
graph_mesamembership, EXISTS, array_agg). Eso se verifica contra la BD con
`probe_mesa_pending_db.py` (SQL real; derivacion confirmed true/false en tx ROLLBACK).

Todos usan `assert`.
"""
import pytest
from starlette.testclient import TestClient

import server

TOKEN = "argos-token-0123456789abcdef"


def _fake(captured, payload=None):
    def inner(project=None, include_confirmed=False, limit=50):
        captured["project"] = project
        captured["include_confirmed"] = include_confirmed
        captured["limit"] = limit
        return payload if payload is not None else {
            "proposals": [], "summary": {"returned": 0, "open": 0, "confirmed": 0}
        }
    return inner


def _client():
    return TestClient(server.app)


def _post(body=None, token=TOKEN):
    kw = {"headers": {"Authorization": f"Bearer {token}"}}
    if body is not None:
        kw["json"] = body
    return _client().post("/argos/v1/mesa_pending", **kw)


# ──────────────────────────── AUTH ────────────────────────────

def test_pending_fail_closed_sin_token(monkeypatch):
    monkeypatch.delenv("ARGOS_BEARER_TOKEN", raising=False)
    r = _post({}, token="loquesea")
    assert r.status_code == 503, f"esperaba 503, dio {r.status_code}"
    print("[OK] mesa_pending fail-closed sin ARGOS_BEARER_TOKEN")


def test_pending_bearer_malo_401(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post({}, token="nope")
    assert r.status_code == 401, f"esperaba 401, dio {r.status_code}"
    print("[OK] mesa_pending 401 con bearer invalido")


def test_pending_rechaza_token_del_hub(monkeypatch):
    monkeypatch.setenv("BFF_BEARER_TOKEN", "hub-token-0123456789abcdef")
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", "argos-token-fedcba9876543210")
    r = _post({}, token="hub-token-0123456789abcdef")
    assert r.status_code == 401, f"el token del Hub no debe autorizar; dio {r.status_code}"
    print("[OK] mesa_pending rechaza el token del Hub")


# ──────────────────────────── BODY / DEFAULTS ────────────────────────────

def test_pending_sin_body_usa_defaults(monkeypatch):
    """Sin body, el endpoint sirve con project=None, include_confirmed=False, limit=50."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "get_pending_proposals", _fake(cap))
    r = _post(None)
    assert r.status_code == 200, f"dio {r.status_code}"
    assert cap == {"project": None, "include_confirmed": False, "limit": 50}, cap
    print("[OK] mesa_pending sin body -> defaults (solo cola abierta)")


def test_pending_default_no_incluye_confirmed(monkeypatch):
    """Contrafactual: si no se pide include_confirmed, el backend lo recibe False
    (la cola abierta excluye lo ya tatuado). Muerde si alguien cambia el default."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "get_pending_proposals", _fake(cap))
    r = _post({"project": "inducop"})
    assert r.status_code == 200
    assert cap["include_confirmed"] is False, f"default debe ser False: {cap}"
    assert cap["project"] == "inducop"
    print("[OK] mesa_pending default include_confirmed=False")


def test_pending_pasa_parametros(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "get_pending_proposals", _fake(cap))
    r = _post({"project": "mirador", "include_confirmed": True, "limit": 10})
    assert r.status_code == 200
    assert cap == {"project": "mirador", "include_confirmed": True, "limit": 10}, cap
    print("[OK] mesa_pending pasa project/include_confirmed/limit al backend")


def test_pending_body_no_dict_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/argos/v1/mesa_pending", json=["no", "dict"],
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"dio {r.status_code}"
    print("[OK] mesa_pending 400 con body no-objeto")


def test_pending_include_confirmed_no_bool_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post({"include_confirmed": "si"})
    assert r.status_code == 400, f"dio {r.status_code}"
    print("[OK] mesa_pending 400 con include_confirmed no-booleano")


def test_pending_project_no_texto_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post({"project": 123})
    assert r.status_code == 400, f"dio {r.status_code}"
    print("[OK] mesa_pending 400 con project no-texto")


def test_pending_limit_fuera_de_rango_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    for bad in (0, 201, True):
        r = _post({"limit": bad})
        assert r.status_code == 400, f"limit={bad!r} esperaba 400, dio {r.status_code}"
    print("[OK] mesa_pending 400 con limit fuera de rango (0, 201, bool)")


# ──────────────────────────── PASSTHROUGH ────────────────────────────

def test_pending_devuelve_payload_del_backend(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    payload = {
        "proposals": [{"emit_id": "e1", "session_id": "inducop-1", "confirmed": False,
                       "landed_mesas": [], "concepts": ["a"], "tattooed_concepts": 0}],
        "summary": {"returned": 1, "open": 1, "confirmed": 0},
    }
    monkeypatch.setattr(server, "get_pending_proposals", _fake({}, payload))
    r = _post({})
    assert r.status_code == 200
    data = r.json()
    assert data["summary"] == {"returned": 1, "open": 1, "confirmed": 0}
    assert data["proposals"][0]["emit_id"] == "e1"
    print("[OK] mesa_pending devuelve el payload del backend tal cual")


def test_pending_backend_falla_503(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)

    def boom(project=None, include_confirmed=False, limit=50):
        raise RuntimeError("db caida")
    monkeypatch.setattr(server, "get_pending_proposals", boom)
    r = _post({})
    assert r.status_code == 503, f"esperaba 503, dio {r.status_code}"
    print("[OK] mesa_pending 503 cuando el backend falla")


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v", "-s"]))
