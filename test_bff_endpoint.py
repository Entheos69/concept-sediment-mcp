"""
Tests del endpoint BFF read-only (Opcion B del contrato Antigravity 2026-12-02).

Contrato: docs vuelo/RESPUESTA_CodeMCP_contrato_lectura_hub_2026-12-11.

Cubre, SIN BD ni OpenAI (se monkeypatchea search_concepts / get_concept_with_relations):
  - Auth bearer: fail-closed sin token, 401 sin/ con token malo, 200 con token bueno.
  - Allowlist server-side: cero fuga de dominios fuera de los 6 permitidos
    (contrafactual: el concepto fuera de allowlist con la similaridad MAS ALTA
    debe desaparecer -- un verde que no mide no sirve).
  - Truncado al limit preservando ranking.
  - Propagacion de degraded.
  - Validacion de entrada (query/limit/depth) y 404 de grafo.

Todos usan `assert` (ladran bajo pytest y como script). filterwarnings=error
convierte un `return` accidental en rojo (SOL return-vs-assert 2026-09-19).
"""
import json

import pytest
from starlette.testclient import TestClient

import server

TOKEN = "secreto-de-prueba-0123456789abcdef"

# Dos permitidos y dos PROHIBIDOS. El prohibido 'electronica' lleva la similaridad
# MAS ALTA a proposito: si el filtro fuera cosmetico, se colaria arriba del todo.
FAKE_CONCEPTS = [
    {"name": "prohibido electronica", "domains": ["electronica_potencia"],
     "type": "event", "status": "active", "weight": 1.0, "similarity": 0.95},
    {"name": "permitido doc", "domains": ["documentation"],
     "type": "event", "status": "active", "weight": 1.0, "similarity": 0.80},
    {"name": "prohibido frontend", "domains": ["frontend", "design_system"],
     "type": "event", "status": "active", "weight": 0.7, "similarity": 0.70},
    {"name": "permitido workflow", "domains": ["workflow_protocols", "devops"],
     "type": "event", "status": "active", "weight": 0.7, "similarity": 0.60},
]
PERMITIDOS = {"permitido doc", "permitido workflow"}
PROHIBIDOS = {"prohibido electronica", "prohibido frontend"}


def _fake_search(degraded=False, warning=None):
    def inner(query, domain=None, project=None, limit=10):
        out = {
            "count": len(FAKE_CONCEPTS),
            "search_mode": "lexical" if degraded else "embedding",
            "degraded": degraded,
            "concepts": list(FAKE_CONCEPTS),
        }
        if warning:
            out["warning"] = warning
        return out
    return inner


# ──────────────────────────── AUTH ────────────────────────────

def test_token_sin_configurar_falla_cerrado(monkeypatch):
    """Sin BFF_BEARER_TOKEN el server NO sirve (None -> 503). Nunca abierto."""
    monkeypatch.delenv("BFF_BEARER_TOKEN", raising=False)
    assert server._bff_token_ok("Bearer loquesea") is None, (
        "sin token configurado debe devolver None (fail-closed), no autorizar"
    )
    print("[OK] fail-closed sin token configurado")


def test_token_valido_vs_invalido(monkeypatch):
    monkeypatch.setenv("BFF_BEARER_TOKEN", TOKEN)
    assert server._bff_token_ok(None) is False, "header ausente debe rechazar"
    assert server._bff_token_ok("Bearer malo") is False, "token malo debe rechazar"
    assert server._bff_token_ok(TOKEN) is False, "sin prefijo 'Bearer ' debe rechazar"
    assert server._bff_token_ok(f"Bearer {TOKEN}") is True, "token correcto debe autorizar"
    print("[OK] bearer valido/invalido discriminado")


# ─────────────────────────── ALLOWLIST ───────────────────────────

def test_allowlist_cero_fuga_contrafactual():
    """El filtro debe eliminar TODO dominio fuera de la allowlist.

    Contrafactual: el prohibido con similarity 0.95 esta en la ENTRADA; si
    aparece en la SALIDA, el filtro no mide.
    """
    entrada_names = {c["name"] for c in FAKE_CONCEPTS}
    assert PROHIBIDOS <= entrada_names, "fixture mal armado: faltan los prohibidos"

    filtrados = server._bff_filter_allowlist(FAKE_CONCEPTS, limit=10)
    salida_names = {c["name"] for c in filtrados}

    assert salida_names == PERMITIDOS, (
        f"fuga de allowlist: salida={salida_names}, esperado={PERMITIDOS}"
    )
    assert not (PROHIBIDOS & salida_names), (
        f"concepto prohibido se colo: {PROHIBIDOS & salida_names}"
    )
    print("[OK] cero fuga de dominios fuera de allowlist (incluido el top-similarity)")


def test_allowlist_trunca_preservando_ranking():
    """Con mas permitidos que limit, devuelve exactamente limit en orden de entrada."""
    muchos = [
        {"name": f"doc-{i}", "domains": ["documentation"], "similarity": 1.0 - i * 0.01}
        for i in range(10)
    ]
    filtrados = server._bff_filter_allowlist(muchos, limit=3)
    assert len(filtrados) == 3, f"esperaba 3, dio {len(filtrados)}"
    assert [c["name"] for c in filtrados] == ["doc-0", "doc-1", "doc-2"], (
        "no preservo el ranking de entrada al truncar"
    )
    print("[OK] truncado a limit preservando ranking")


def test_allowlist_constante_son_los_seis(monkeypatch):
    """La allowlist es exactamente los 6 dominios del contrato S209, ni mas ni menos."""
    esperado = {
        "business_logic", "customer_intel", "documentation",
        "ux_patterns", "workflow_protocols", "user_communication",
    }
    assert server.BFF_ALLOWED_DOMAINS == esperado, (
        f"allowlist drifteo: {set(server.BFF_ALLOWED_DOMAINS) ^ esperado}"
    )
    print("[OK] allowlist == los 6 dominios del contrato")


# ─────────────────────────── PAYLOAD ───────────────────────────

def test_payload_shape_y_degraded_se_propaga(monkeypatch):
    monkeypatch.setattr(server, "search_concepts",
                        _fake_search(degraded=True, warning="motor caido"))
    payload = server._bff_search_payload("q", limit=5)

    assert payload["degraded"] is True, "degraded debe propagarse"
    assert payload.get("warning") == "motor caido", "warning debe propagarse"
    assert payload["count"] == len(PERMITIDOS), "count debe contar solo allowlisted"
    salida = {c["name"] for c in payload["concepts"]}
    assert salida == PERMITIDOS, f"fuga en payload: {salida}"
    print("[OK] shape de payload + degraded/warning propagados + solo allowlisted")


# ─────────────────────────── HTTP (TestClient) ───────────────────────────

def _client():
    # Sin `with`: no se dispara el lifespan (no toca BD). Los handlers BFF no
    # dependen de request.state, solo del modulo.
    return TestClient(server.app)


def test_http_sin_token_configurado_503(monkeypatch):
    monkeypatch.delenv("BFF_BEARER_TOKEN", raising=False)
    r = _client().post("/bff/v1/search", json={"query": "x"})
    assert r.status_code == 503, f"esperaba 503, dio {r.status_code}"
    print("[OK] HTTP 503 sin token configurado (fail-closed)")


def test_http_sin_authorization_401(monkeypatch):
    monkeypatch.setenv("BFF_BEARER_TOKEN", TOKEN)
    r = _client().post("/bff/v1/search", json={"query": "x"})
    assert r.status_code == 401, f"esperaba 401, dio {r.status_code}"
    print("[OK] HTTP 401 sin Authorization")


def test_http_bearer_malo_401(monkeypatch):
    monkeypatch.setenv("BFF_BEARER_TOKEN", TOKEN)
    r = _client().post("/bff/v1/search", json={"query": "x"},
                       headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401, f"esperaba 401, dio {r.status_code}"
    print("[OK] HTTP 401 con bearer invalido")


def test_http_search_happy_200_sin_fuga(monkeypatch):
    monkeypatch.setenv("BFF_BEARER_TOKEN", TOKEN)
    monkeypatch.setattr(server, "search_concepts", _fake_search())
    r = _client().post("/bff/v1/search", json={"query": "x", "limit": 10},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    body = r.json()
    names = {c["name"] for c in body["concepts"]}
    assert names == PERMITIDOS, f"fuga por HTTP: {names}"
    assert body["count"] == 2
    print("[OK] HTTP 200 happy path, cero fuga end-to-end")


def test_http_query_vacio_400(monkeypatch):
    monkeypatch.setenv("BFF_BEARER_TOKEN", TOKEN)
    r = _client().post("/bff/v1/search", json={"query": "   "},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] HTTP 400 con query vacio")


def test_http_limit_fuera_de_rango_400(monkeypatch):
    monkeypatch.setenv("BFF_BEARER_TOKEN", TOKEN)
    r = _client().post("/bff/v1/search", json={"query": "x", "limit": 999},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] HTTP 400 con limit fuera de rango")


def test_http_graph_404(monkeypatch):
    monkeypatch.setenv("BFF_BEARER_TOKEN", TOKEN)
    monkeypatch.setattr(server, "get_concept_with_relations",
                        lambda concept_name, depth: None)
    r = _client().post("/bff/v1/graph", json={"concept_name": "no existe"},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 404, f"esperaba 404, dio {r.status_code}"
    print("[OK] HTTP 404 cuando el concepto no existe")


def test_http_graph_happy_200(monkeypatch):
    monkeypatch.setenv("BFF_BEARER_TOKEN", TOKEN)
    fake_graph = {"concept": {"name": "c"}, "outgoing_relations": [],
                  "incoming_relations": [], "recent_occurrences": []}
    monkeypatch.setattr(server, "get_concept_with_relations",
                        lambda concept_name, depth: fake_graph)
    r = _client().post("/bff/v1/graph", json={"concept_name": "c", "depth": 1},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    assert r.json()["concept"]["name"] == "c"
    print("[OK] HTTP 200 grafo happy path")


if __name__ == "__main__":
    import inspect
    import sys

    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = failed = 0
    for t in tests:
        mp = pytest.MonkeyPatch()
        try:
            if inspect.signature(t).parameters:
                t(mp)
            else:
                t()
            passed += 1
        except AssertionError as e:
            failed += 1
            print(f"  [ERROR] {t.__name__}: {e}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  [EXCEPCION] {t.__name__}: {e}")
        finally:
            mp.undo()

    print("=" * 60)
    print(f"RESULTADO: {passed} pass / {failed} fail")
    sys.exit(0 if failed == 0 else 1)
