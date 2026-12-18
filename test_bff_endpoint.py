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


# ═══════════════════════ SUPERFICIE ARGOS (RFC F2) ═══════════════════════
# thread (scoped a ARGOS_ALLOWED_DOMAINS, declara out_of_scope) + alerts (SIN
# filtrar). Bearer propio ARGOS_BEARER_TOKEN, aislado del Hub.

# 'electronica_potencia' esta FUERA de la allowlist de Argos a proposito.
THREAD_MAP = {
    "en-scope": [{
        "name": "doc concept", "status": "active", "weight": 1.0,
        "type": "principle", "domains": ["documentation"], "last_seen": "2026-12-01",
    }],
    "fuera-scope": [{
        "name": "elec concept", "status": "active", "weight": 1.0,
        "type": "event", "domains": ["electronica_potencia"], "last_seen": "2026-12-01",
    }],
    "ausente": [],
}


def _fake_thread_search(mapping):
    def inner(query, project=None, limit=3):
        return list(mapping.get(query, []))
    return inner


FAKE_ALERTS = {
    # Fractura en un dominio FUERA de la allowlist de Argos: contrafactual de
    # "sin filtrar" -- si algo filtrara por dominio, esta fractura desapareceria.
    "fractures": {
        "criticas": [{"name": "fract elec", "domains": ["electronica_potencia"]}],
        "moderadas": [], "bajas": [], "total": 1,
    },
    "missing_vaccines": [{"directive": "X", "severity": "critical"}],
    "relation_discards": {"total_pending": 0},
    "concepts_no_domains": [],
    "summary": {"fractures_count": 1},
}


# ──────────────────────── AUTH (bearer propio) ────────────────────────

def test_argos_fail_closed_sin_token(monkeypatch):
    """Sin ARGOS_BEARER_TOKEN, Argos NO sirve (503). Nunca abierto."""
    monkeypatch.delenv("ARGOS_BEARER_TOKEN", raising=False)
    r = _client().post("/argos/v1/alerts", json={},
                       headers={"Authorization": "Bearer loquesea"})
    assert r.status_code == 503, f"esperaba 503, dio {r.status_code}"
    print("[OK] argos fail-closed sin ARGOS_BEARER_TOKEN")


def test_argos_independiente_del_bearer_del_hub(monkeypatch):
    """El Hub configurado NO configura Argos: secretos separados, fail-closed."""
    monkeypatch.setenv("BFF_BEARER_TOKEN", TOKEN)
    monkeypatch.delenv("ARGOS_BEARER_TOKEN", raising=False)
    r = _client().post("/argos/v1/thread", json={"concepts": ["x"]},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 503, (
        f"Argos sin su token debe fallar-cerrado aunque el Hub lo tenga; dio {r.status_code}"
    )
    print("[OK] argos independiente del bearer del Hub (fail-closed)")


def test_argos_rechaza_el_token_del_hub(monkeypatch):
    """Con ambos configurados distintos, el token del Hub NO autoriza Argos."""
    monkeypatch.setenv("BFF_BEARER_TOKEN", "hub-token-0123456789abcdef")
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", "argos-token-fedcba9876543210")
    r = _client().post("/argos/v1/alerts", json={},
                       headers={"Authorization": "Bearer hub-token-0123456789abcdef"})
    assert r.status_code == 401, (
        f"el token del Hub NO debe autorizar Argos; dio {r.status_code}"
    )
    print("[OK] argos rechaza el token del Hub (aislamiento de secretos)")


def test_argos_bearer_malo_401(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/argos/v1/alerts", json={},
                       headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401, f"esperaba 401, dio {r.status_code}"
    print("[OK] argos 401 con bearer invalido")


# ──────────────────────── allowlist separada ────────────────────────

def test_argos_allowlist_separada_del_hub():
    """Objeto SEPARADO de BFF_ALLOWED_DOMAINS (puede driftear), mismos 6 hoy."""
    assert server.ARGOS_ALLOWED_DOMAINS is not server.BFF_ALLOWED_DOMAINS, (
        "deben ser frozensets distintas, no el mismo objeto"
    )
    esperado = {
        "business_logic", "customer_intel", "documentation",
        "ux_patterns", "workflow_protocols", "user_communication",
    }
    assert set(server.ARGOS_ALLOWED_DOMAINS) == esperado, (
        f"semilla de allowlist Argos drifteo: {set(server.ARGOS_ALLOWED_DOMAINS) ^ esperado}"
    )
    print("[OK] argos allowlist separada del Hub (semilla = 6 activos)")


# ──────────────────────── /argos/v1/thread ────────────────────────

def test_argos_thread_scope_declara_out_of_scope(monkeypatch):
    """In-scope se queda; fuera-scope NO fuga y cuenta en out_of_scope;
    no_encontrado se preserva (ausencia legitima, no recorte)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    monkeypatch.setattr(server, "search_concepts_by_text",
                        _fake_thread_search(THREAD_MAP))
    r = _client().post(
        "/argos/v1/thread",
        json={"concepts": ["en-scope", "fuera-scope", "ausente"],
              "include_graph": False},
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    body = r.json()

    matched = {e.get("matched_concept") for e in body["coverage"]
               if e["status"] != "no_encontrado"}
    assert matched == {"doc concept"}, f"fuga de scope en thread: {matched}"
    # Contrafactual: el fuera-scope estaba en la ENTRADA; no debe estar en NINGUN entry.
    todos = json.dumps(body)
    assert "elec concept" not in todos, "concepto fuera de scope se colo en el payload"
    assert body["summary"]["out_of_scope"] == 1, body["summary"]
    assert body["summary"]["missing_from_graph"] == 1, body["summary"]
    assert body["summary"]["found_in_scope"] == 1, body["summary"]
    print("[OK] argos thread: in-scope kept, out_of_scope declarado, no_encontrado preservado")


def test_argos_thread_concepts_vacio_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/argos/v1/thread", json={"concepts": []},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] argos thread 400 con concepts vacio")


# ──────────────────────── /argos/v1/alerts (sin filtrar) ────────────────────────

def test_argos_alerts_sin_filtrar(monkeypatch):
    """Las alertas viajan completas; una fractura fuera de la allowlist de
    Argos NO se filtra (contrafactual: estaba en un dominio prohibido)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    monkeypatch.setattr(server, "get_all_alerts", lambda project=None: FAKE_ALERTS)
    r = _client().post("/argos/v1/alerts", json={},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    body = r.json()
    assert body["fractures"]["criticas"][0]["name"] == "fract elec", (
        "la fractura fuera de allowlist debe seguir presente (sin filtrar)"
    )
    assert body["missing_vaccines"][0]["directive"] == "X", "vacunas deben viajar"
    assert body["summary"]["fractures_count"] == 1
    print("[OK] argos alerts: sin filtrar (fractura fuera de allowlist presente)")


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
