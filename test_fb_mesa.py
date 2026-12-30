"""
Tests del endpoint F-b /argos/v1/mesa_resolve (candado MTV-de-mesa).

Contrato: ACUERDO CodeCS<->CodeMCP 2026-12-29 (F-b + transporte del emit),
enmendado a Opcion B (resolver por Mesa.name exacto; la Mesa no tiene slug).

Cubre SIN BD (se monkeypatchea server.resolve_mesa_fb):
  - Auth bearer propio de Argos: fail-closed sin token (503), 401 con token malo.
  - Validacion de entrada: concepts ausente/vacio/no-texto, include_archived.
  - Opcion B (contrafactual que muerde): la `etiqueta` es el NOMBRE crudo de la
    mesa -> mayusculas/espacios son VALIDOS (200) y llega al backend solo con
    .strip() de bordes. Si alguien reintrodujera un rechazo tipo slugify, este
    test se pone rojo.
  - Jurisdiccion de tau (contrafactual): el endpoint NO inyecta 'resolucion' ni
    toca el score crudo -- Argos aplica tau. El payload del backend pasa tal cual.

NOTA (brecha cerrada 2026-12-29): estos tests monkeypatchean el backend, asi que
NO ejecutan el SQL real -- por eso un `me.slug` inexistente paso verde hasta prod.
El SQL real se verifica aparte, contra la BD, con `probe_fb_mesa_db.py` ANTES de
pushear (paso-3 del ciclo). No borrar esa doble cobertura.

Todos usan `assert` (ladran bajo pytest y como script).
"""
import json

import pytest
from starlette.testclient import TestClient

import server

TOKEN = "argos-token-0123456789abcdef"

# Payload que DEVUELVE el backend (score CRUDO, sin resolucion: el endpoint lo
# pasa tal cual; Argos aplicara tau). 'resolucion' NUNCA debe aparecer en la
# respuesta del endpoint -> si apareciera, el endpoint usurpo la cancha de Argos.
# Opcion B: candidatas = {mesa:<name>, score}; la Mesa no tiene slug.
FAKE_PAYLOAD = {
    "exact_match": False,
    "etiqueta": "Tiempo Grafo",
    "scored_concepts": 4,
    "candidatas": [
        {"mesa": "Tiempo Grafo", "score": 0.75},
        {"mesa": "Mesa Vieja", "score": 0.25},
    ],
}


def _fake_resolve(captured=None):
    def inner(etiqueta, concept_names, include_archived=False):
        if captured is not None:
            captured["etiqueta"] = etiqueta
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


# ──────────────────────────── OPCION B: nombre crudo (contrafactual) ────────────────────────────

def test_mesa_etiqueta_nombre_crudo_aceptada(monkeypatch):
    """CONTRAFACTUAL Opcion B: la etiqueta es el NOMBRE crudo de la mesa ->
    mayusculas y espacios son VALIDOS (200), no 400. Llega al backend solo con
    .strip() de bordes. Si alguien reintrodujera un rechazo tipo slugify (el viejo
    400 anti-gemelo), este test se pone rojo: bajo B ya no hay normalizador que
    prevenir por ese lado (la Mesa no tiene slug)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "resolve_mesa_fb", _fake_resolve(cap))
    r = _client().post(
        "/argos/v1/mesa_resolve",
        json={"concepts": ["x"], "etiqueta": "  Tiempo Grafo  "},
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert r.status_code == 200, f"nombre crudo debio aceptarse (200), dio {r.status_code}"
    assert cap["etiqueta"] == "Tiempo Grafo", f"debio llegar stripeado, llego {cap.get('etiqueta')!r}"
    print("[OK] mesa_resolve acepta el nombre crudo de la mesa (strip de bordes), sin rechazo slugify")


# ──────────────────────────── JURISDICCION DE TAU (contrafactual) ────────────────────────────

def test_mesa_happy_pasa_score_crudo_sin_resolucion(monkeypatch):
    """El endpoint devuelve el payload del backend TAL CUAL: score crudo +
    exact_match, SIN inyectar 'resolucion' (eso lo aplica Argos con tau)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "resolve_mesa_fb", _fake_resolve(cap))
    r = _client().post(
        "/argos/v1/mesa_resolve",
        json={"concepts": ["a", "b", "c", "d"], "etiqueta": "Tiempo Grafo"},
        headers={"Authorization": f"Bearer {TOKEN}"},
    )
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    body = r.json()
    # El payload paso sin modificar.
    assert body["candidatas"][0]["score"] == 0.75, body
    assert body["exact_match"] is False, body
    # Opcion B: las candidatas NO llevan slug (la Mesa no tiene).
    assert "slug" not in body["candidatas"][0], f"candidatas no debe traer slug: {body}"
    # CONTRAFACTUAL de jurisdiccion: el endpoint NO aplica tau ni emite resolucion.
    todo = json.dumps(body)
    assert "resolucion" not in todo, f"el endpoint usurpo la cancha de Argos: {body}"
    # Lo que recibio el backend: el nombre tal cual, concepts tal cual.
    assert cap["etiqueta"] == "Tiempo Grafo", cap
    assert cap["concept_names"] == ["a", "b", "c", "d"], cap
    print("[OK] mesa_resolve pasa score crudo + exact_match sin inyectar resolucion ni slug")


def test_mesa_sin_etiqueta_ok(monkeypatch):
    """etiqueta es opcional: solo overlap de conceptos (resolucion 'nueva' la
    decide Argos si no hay candidatas sobre tau)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "resolve_mesa_fb", _fake_resolve(cap))
    r = _client().post("/argos/v1/mesa_resolve", json={"concepts": ["a", "b"]},
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200, f"esperaba 200, dio {r.status_code}"
    assert cap["etiqueta"] is None, f"etiqueta debio ser None, fue {cap.get('etiqueta')!r}"
    print("[OK] mesa_resolve sin etiqueta -> None al backend")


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
