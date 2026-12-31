"""
Tests del endpoint POST /argos/v1/mesa_ingest (valvula push-at-emit A').

Contrato: ACUERDO CodeCS<->CodeMCP 83aa8c3 §1/§2/§4 (valvula separada de una
sola tabla, upsert idempotente por emit_id, bearer fail-closed, cota de tamano).

Cubre SIN BD (se monkeypatchea server.upsert_mesa_proposal):
  - Auth bearer propio de Argos: fail-closed sin token (503), 401 con token malo,
    aislamiento del token del Hub.
  - Validacion de entrada: emit_id, concepts (1-50), accion (enum), author,
    mesa_propuesta, ts, cota de tamano (413).
  - Contrafactuales que MUERDEN: derivacion de project del prefijo de session_id;
    project explicito gana; extraccion de author{human,ia}; el handler NO pasa
    `estatus` (lo fuerza el SQL a 'pending'); el `raw` que llega al backend es el
    body completo; el endpoint devuelve el `inserted` del backend tal cual.

NOTA (leccion verde-que-no-mide): estos tests monkeypatchean el backend, asi que
NO ejecutan el SQL real del UPSERT. El SQL real (INSERT...ON CONFLICT, CAST JSONB,
RETURNING xmax=0) se verifica aparte contra la BD con `probe_mesa_ingest_db.py`
(transaccion con ROLLBACK, cero escritura durable) ANTES de pushear. No borrar la
doble cobertura: aqui las ramas de validacion, alla que el SQL compile y ejecute.

Todos usan `assert` (ladran bajo pytest y como script).
"""
import json

import pytest
from starlette.testclient import TestClient

import server

TOKEN = "argos-token-0123456789abcdef"


def _capturing_fake(captured):
    """Reemplaza upsert_mesa_proposal: captura kwargs y devuelve un result fake."""
    def inner(**kwargs):
        captured.clear()
        captured.update(kwargs)
        return {
            "ok": True,
            "emit_id": kwargs.get("emit_id"),
            "inserted": True,
            "audit_id": "00000000-0000-0000-0000-000000000000",
        }
    return inner


def _client():
    # Sin `with`: no se dispara el lifespan (no toca BD). El handler solo depende
    # del modulo (bearer + backend monkeypatcheado).
    return TestClient(server.app)


def _ok_body(**over):
    body = {"emit_id": "a" * 64, "concepts": ["Concepto Uno", "Concepto Dos"]}
    body.update(over)
    return body


def _post(body, token=TOKEN):
    return _client().post(
        "/argos/v1/mesa_ingest", json=body,
        headers={"Authorization": f"Bearer {token}"},
    )


# ──────────────────────────── AUTH (bearer propio Argos) ────────────────────────────

def test_ingest_fail_closed_sin_token(monkeypatch):
    """Sin ARGOS_BEARER_TOKEN, la valvula NO sirve (503). Nunca abierta."""
    monkeypatch.delenv("ARGOS_BEARER_TOKEN", raising=False)
    r = _post(_ok_body(), token="loquesea")
    assert r.status_code == 503, f"esperaba 503, dio {r.status_code}"
    print("[OK] mesa_ingest fail-closed sin ARGOS_BEARER_TOKEN")


def test_ingest_bearer_malo_401(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(), token="nope")
    assert r.status_code == 401, f"esperaba 401, dio {r.status_code}"
    print("[OK] mesa_ingest 401 con bearer invalido")


def test_ingest_rechaza_token_del_hub(monkeypatch):
    """El bearer del Hub NO autoriza la valvula de ingest (aislamiento)."""
    monkeypatch.setenv("BFF_BEARER_TOKEN", "hub-token-0123456789abcdef")
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", "argos-token-fedcba9876543210")
    r = _post(_ok_body(), token="hub-token-0123456789abcdef")
    assert r.status_code == 401, f"el token del Hub no debe autorizar ingest; dio {r.status_code}"
    print("[OK] mesa_ingest rechaza el token del Hub")


# ──────────────────────────── VALIDACION DE ENTRADA ────────────────────────────

def test_ingest_emit_id_ausente_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    body = _ok_body()
    del body["emit_id"]
    r = _post(body)
    assert r.status_code == 400, f"esperaba 400 sin emit_id, dio {r.status_code}"
    print("[OK] mesa_ingest 400 sin emit_id")


def test_ingest_emit_id_vacio_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(emit_id="   "))
    assert r.status_code == 400, f"esperaba 400 con emit_id vacio, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con emit_id vacio")


def test_ingest_emit_id_muy_largo_400(monkeypatch):
    """emit_id es PK VARCHAR(128): >128 se rechaza antes de tocar BD."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(emit_id="x" * 129))
    assert r.status_code == 400, f"esperaba 400 con emit_id largo, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con emit_id > 128")


def test_ingest_concepts_ausente_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    body = _ok_body()
    del body["concepts"]
    r = _post(body)
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] mesa_ingest 400 sin concepts")


def test_ingest_concepts_vacio_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(concepts=[]))
    assert r.status_code == 400, f"esperaba 400, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con concepts vacio")


def test_ingest_concepts_demasiados_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(concepts=[f"c{i}" for i in range(51)]))
    assert r.status_code == 400, f"esperaba 400 con 51 concepts, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con >50 concepts")


def test_ingest_concepts_no_texto_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(concepts=["ok", ""]))
    assert r.status_code == 400, f"esperaba 400 con concept vacio, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con concept no-texto/vacio")


def test_ingest_accion_invalida_400(monkeypatch):
    """Contrafactual del enum: una accion fuera del set se rechaza."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(accion="inventada"))
    assert r.status_code == 400, f"esperaba 400 con accion invalida, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con accion fuera del enum")


def test_ingest_accion_valida_pasa(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "upsert_mesa_proposal", _capturing_fake(cap))
    r = _post(_ok_body(accion="refina-activo"))
    assert r.status_code == 200, f"esperaba 200 con accion valida, dio {r.status_code}"
    assert cap["accion"] == "refina-activo"
    print("[OK] mesa_ingest acepta accion del enum y la pasa al backend")


def test_ingest_author_no_dict_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(author="yo"))
    assert r.status_code == 400, f"esperaba 400 con author no-dict, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con author no-objeto")


def test_ingest_mesa_propuesta_no_dict_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(mesa_propuesta=["no", "dict"]))
    assert r.status_code == 400, f"esperaba 400 con mesa_propuesta no-dict, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con mesa_propuesta no-objeto")


def test_ingest_ts_no_texto_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _post(_ok_body(ts=12345))
    assert r.status_code == 400, f"esperaba 400 con ts no-texto, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con ts no-ISO")


def test_ingest_body_no_dict_400(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    r = _client().post("/argos/v1/mesa_ingest", json=["no", "dict"],
                       headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 400, f"esperaba 400 con body no-objeto, dio {r.status_code}"
    print("[OK] mesa_ingest 400 con body no-objeto")


def test_ingest_cota_de_tamano_413(monkeypatch):
    """Contrafactual de la cota (ACUERDO §1): payload > 64 KiB -> 413."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    big = _ok_body(filler="A" * (server.MAX_INGEST_BYTES + 100))
    r = _post(big)
    assert r.status_code == 413, f"esperaba 413 por cota, dio {r.status_code}"
    print("[OK] mesa_ingest 413 cuando el payload excede la cota")


# ──────────────────────────── LOGICA (contrafactuales que muerden) ────────────────────────────

def test_ingest_project_fallback_del_session_id(monkeypatch):
    """Sin project: se deriva del prefijo del session_id (patron cs_get_discards).

    Muerde si alguien rompe la derivacion: el backend debe recibir 'inducop'.
    """
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "upsert_mesa_proposal", _capturing_fake(cap))
    r = _post(_ok_body(session_id="inducop-2026-12-31-001"))
    assert r.status_code == 200, f"dio {r.status_code}"
    assert cap["project"] == "inducop", f"project derivado mal: {cap.get('project')!r}"
    assert cap["session_id"] == "inducop-2026-12-31-001"
    print("[OK] mesa_ingest deriva project del prefijo del session_id")


def test_ingest_project_explicito_gana(monkeypatch):
    """project explicito del YAML gana sobre el prefijo del session_id (§2)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "upsert_mesa_proposal", _capturing_fake(cap))
    r = _post(_ok_body(session_id="inducop-2026-12-31-001", project="mirador"))
    assert r.status_code == 200, f"dio {r.status_code}"
    assert cap["project"] == "mirador", f"project explicito debio ganar: {cap.get('project')!r}"
    print("[OK] mesa_ingest respeta el project explicito sobre el prefijo")


def test_ingest_extrae_author(monkeypatch):
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "upsert_mesa_proposal", _capturing_fake(cap))
    r = _post(_ok_body(author={"human": "Guardian", "ia": "CodeCS"}))
    assert r.status_code == 200, f"dio {r.status_code}"
    assert cap["author_human"] == "Guardian" and cap["author_ia"] == "CodeCS"
    print("[OK] mesa_ingest extrae author{human,ia}")


def test_ingest_no_pasa_estatus(monkeypatch):
    """El handler NUNCA pasa `estatus`: lo fuerza el SQL a 'pending' (§2).

    Muerde si alguien agrega un passthrough de estatus que dejaria a Argos
    fijar el ciclo de vida (romperia 'confirmed lo deriva CodeMCP').
    """
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "upsert_mesa_proposal", _capturing_fake(cap))
    r = _post(_ok_body(estatus="confirmed"))
    assert r.status_code == 200, f"dio {r.status_code}"
    assert "estatus" not in cap, f"el handler no debe pasar estatus al backend: {cap}"
    print("[OK] mesa_ingest ignora el estatus del emit (lo fuerza el backend)")


def test_ingest_raw_es_el_body_completo(monkeypatch):
    """El `raw` que llega al backend es el body entero (forward-compat)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)
    cap = {}
    monkeypatch.setattr(server, "upsert_mesa_proposal", _capturing_fake(cap))
    body = _ok_body(session_id="x-1", campo_futuro={"algo": 1})
    r = _post(body)
    assert r.status_code == 200, f"dio {r.status_code}"
    assert cap["raw"] == body, "raw debe ser el body completo, sin recortar"
    print("[OK] mesa_ingest preserva el body completo en raw")


def test_ingest_happy_path_devuelve_result_del_backend(monkeypatch):
    """El endpoint devuelve el result del backend (incluye `inserted`) tal cual."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)

    def fake(**kwargs):
        return {"ok": True, "emit_id": kwargs["emit_id"], "inserted": False,
                "audit_id": "11111111-1111-1111-1111-111111111111"}
    monkeypatch.setattr(server, "upsert_mesa_proposal", fake)
    r = _post(_ok_body(emit_id="deadbeef"))
    assert r.status_code == 200, f"dio {r.status_code}"
    data = r.json()
    assert data["ok"] is True and data["inserted"] is False and data["emit_id"] == "deadbeef"
    print("[OK] mesa_ingest pasa el result del backend (ok/inserted/emit_id)")


def test_ingest_backend_falla_503(monkeypatch):
    """Si el backend tira, el endpoint responde 503 (no filtra el stacktrace)."""
    monkeypatch.setenv("ARGOS_BEARER_TOKEN", TOKEN)

    def boom(**kwargs):
        raise RuntimeError("db caida")
    monkeypatch.setattr(server, "upsert_mesa_proposal", boom)
    r = _post(_ok_body())
    assert r.status_code == 503, f"esperaba 503 cuando el backend falla, dio {r.status_code}"
    print("[OK] mesa_ingest 503 cuando el backend falla")


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v", "-s"]))
