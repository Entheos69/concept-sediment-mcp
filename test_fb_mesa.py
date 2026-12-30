"""
Tests del endpoint F-b /argos/v1/mesa_resolve (candado MTV-de-mesa).

Contrato: ACUERDO CodeCS<->CodeMCP 2026-12-29 (F-b + transporte del emit).

Cubre SIN BD (se monkeypatchea server.resolve_mesa_fb):
  - Auth bearer propio de Argos: fail-closed sin token (503), 401 con token malo.
  - Validacion de entrada: concepts ausente/vacio/no-texto, include_archived.
  - Anti-gemelo (contrafactual que muerde): etiqueta_slug sin normalizar
    (mayusculas o espacios) -> 400, NUNCA pasa al backend. Si se borrara el
    chequeo, este test se pone rojo.
  - Jurisdiccion de tau (contrafactual): el endpoint NO inyecta 'resolucion' ni
    toca el score crudo -- Argos aplica tau. El payload del backend pasa tal cual.

Todos usan `assert` (ladran bajo pytest y como script). filterwarnings=error
convierte un `return` accidental en rojo (SOL return-vs-assert 2026-09-19).
"""
import json

import pytest
from starlette.testclient import TestClient

import server

TOKEN = "argos-token-0123456789abcdef"

# Payload que DEVUELVE el backend (score CRUDO, sin resolucion: el endpoint lo
# pasa tal cual; Argos aplicara tau). 'resolucion' NUNCA debe aparecer en la
# respuesta del endpoint -> si apareciera, el endpoint usurpo la cancha de Argos.
FAKE_PAYLOAD = {
    "exact_match": False,
    "etiqueta_slug": "tiempo-grafo",
    "scored_concepts": 4,
    "candidatas": [
        {"mesa": "Tiempo-Grafo", "slug": "tiempo-grafo", "score": 0.75},
        {"mesa": "Mesa Vieja", "slug": "mesa-vieja", "score": 0.25},
    ],
}


def _fake_resolve(captured=None):
    def inner(etiqueta_slug, concept_names, include_archived=False):
        if captured is not None:
            captured["etiqueta_slug"] = etiqueta_slug
            captured["concept_names"] = concept_names
            captured["include_archived"] = include_archived
        return dict(FAKE_PAYLOAD)
    return inner


def _client():
    # Sin `with`: no se dispara el lifespan (no toca BD). El handler solo depende
    # del modulo (bearer + backend monkeypatcheado).
    return TestClient(server.app)


# ──────────────────────────── AUTH (bearer propio Argos) ────────────────────────────

def test_mesa_fail_closed_sin_token(monkeypatch):
    """Sin ARGOS_BEARER_TOKEN, F-b NO sirve (503). Nunca abierto."""
    monkeypatch.delenv("ARGOS_BEARER_TOKEN", raising=False)
    r = _client().post("/argos/v1/mesa_resolve",
                       json={"concepts": ["x"]},
                       headers={"Authorization": "Bearer loquesea"})
    assert r.status_code == 503, f"esperaba 503, dio {r.status_code}"
    print("[OK] mesa_resolve fail-closed sin ARGOS_BEARER_TOKEN")


def test_mesa_bearer_malo_401(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/argos/v1/mesa_resolve",
                       json={"concepts": ["x"]},
                       headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401, f"esperaba 401, dio {r.status_code}"
    print("[OK] mesa_resolve 401 con bearer invalido")


def test_mesa_rechaza_token_del_hub(monkeypatch):
    """El bearer del Hub NO autoriza la superficie Argos (aislamiento)."""
    monkeypatch.setenv("BFF_BEARER_TOKEN", "hub-token-0123456789abcdef")
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", "argos-token-fedcba9876543210")
    r = _client().post("/argos/v1/mesa_resolve",
                       json={"concepts": ["x"]},
                       headers={"Authorization": "Bearer hub-token-0123456789abcdef"})
    assert r.status_code == 401, f"el token del Hub no debe autorizar F-b; dio {r.status_code}"
    print("[OK] mesa_resolve rechaza el token del Hub")


# ──────────────────────────── VALIDACION DE ENTRADA ────────────────────────────

def test_mesa_concepts_ausente_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/argos/v1/mesa_resolve", json={},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] mesa_resolve 400 sin 'concepts'")


def test_mesa_concepts_vacio_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/argos/v1/mesa_resolve", json={"concepts": []},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] mesa_resolve 400 con concepts vacio")


def test_mesa_concepts_no_texto_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/argos/v1/mesa_resolve", json={"concepts": ["ok", 7]},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] mesa_resolve 400 con concepts no-texto")


def test_mesa_include_archived_no_bool_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/argos/v1/mesa_resolve",
                       json={"concepts": ["x"], "include_archived": "si"},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] mesa_resolve 400 con include_archived no-booleano")


# ──────────────────────────── ANTI-GEMELO (contrafactual) ────────────────────────────

def test_mesa_etiqueta_slug_sin_normalizar_400(monkeypatch):
    """CONTRAFACTUAL: un etiqueta_slug con mayusculas/espacios NO esta slugificado
    por Argos -> 400, jamas llega al backend. Si se borrara el chequeo
    anti-gemelo, este test se pone rojo (un normalizador en el server = trampa)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    llamado = {"v": False}

    def no_debe_llamarse(*a, **k):
        llamado["v"] = True
        return dict(FAKE_PAYLOAD)
    monkeypatch.setattr(server, "resolve_mesa_fb", no_debe_llamarse)

    for malo in ("Tiempo-Grafo", "tiempo grafo", "Tiempo Grafo Mesa"):
        r = _client().post("/argos/v1/mesa_resolve",
                           json={"concepts": ["x"], "etiqueta_slug": malo},
                           headers={"Authorization": f"Bearer {TOKEN}"})
        assert r.status_code == 400, f"'{malo}' debio dar 400, dio {r.status_code}"
    assert not llamado["v"], "el backend NO debe invocarse con etiqueta_slug sin normalizar"
    print("[OK] mesa_resolve 400 anti-gemelo: etiqueta_slug sin normalizar nunca llega al backend")


# ──────────────────────────── JURISDICCION DE TAU (contrafactual) ────────────────────────────

def test_mesa_happy_pasa_score_crudo_sin_resolucion(monkeypatch):
    """El endpoint devuelve el payload del backend TAL CUAL: score crudo +
    exact_match, SIN inyectar 'resolucion' (eso lo aplica Argos con tau)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "resolve_mesa_fb", _fake_resolve(cap))
    r = _client().post(
        "/argos/v1/mesa_resolve",
        json={"concepts": ["a", "b", "c", "d"], "etiqueta_slug": "tiempo-grafo"},
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    body = r.json()
    # El payload paso sin modificar.
    assert body["candidatas"][0]["score"] == 0.75, body
    assert body["exact_match"] is False, body
    # CONTRAFACTUAL de jurisdiccion: el endpoint NO aplica tau ni emite resolucion.
    todo = json.dumps(body)
    assert "resolucion" not in todo, f"el endpoint usurpo la cancha de Argos: {body}"
    # Lo que recibio el backend: slug normalizado intacto, concepts tal cual.
    assert cap["etiqueta_slug"] == "tiempo-grafo", cap
    assert cap["concept_names"] == ["a", "b", "c", "d"], cap
    print("[OK] mesa_resolve pasa score crudo + exact_match sin inyectar resolucion")


def test_mesa_sin_etiqueta_ok(monkeypatch):
    """etiqueta_slug es opcional: solo overlap de conceptos (resolucion 'nueva'
    la decide Argos si no hay candidatas sobre tau)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "resolve_mesa_fb", _fake_resolve(cap))
    r = _client().post("/argos/v1/mesa_resolve", json={"concepts": ["a", "b"]},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    assert cap["etiqueta_slug"] is None, f"etiqueta_slug debio ser None, fue {cap['etiqueta_slug']}"
    print("[OK] mesa_resolve sin etiqueta_slug -> None al backend")


if __name__ == "__main__":
    import inspect
    import sys

    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = failed = 0
    for t in tests:
        mp = pytest.MonkeyPatch()
        try:
            if "monkeypatch" in inspect.signature(t).parameters:
                t(mp)
            else:
                t()
            passed += 1
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"[FAIL] {t.__name__}: {e}")
        finally:
            mp.undo()
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
