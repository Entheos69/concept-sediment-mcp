"""
Tests de _get_database_url: el driver psycopg2 debe quedar EXPLICITO en el URL.

Causa (2026-12-12): sqlalchemy>=2.0 sin pin exacto resolvio a 2.1.10 en el build;
2.1 cambio el driver default de 'postgresql://' de psycopg2 a psycopg v3, que no
esta instalado -> engine crashea al arrancar -> healthcheck sin respuesta -> deploy
caido. db.py ahora fija 'postgresql+psycopg2://' en el URL, independiente del default
version-dependiente de SQLAlchemy.

Funcion pura: no abre conexion. `assert` (ladra bajo pytest y como script).
"""
import pytest

import db


def test_postgres_scheme_normaliza_y_fija_driver(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@h:5432/cs")
    out = db._get_database_url()
    assert out == "postgresql+psycopg2://u:p@h:5432/cs", out
    print("[OK] postgres:// -> postgresql+psycopg2://")


def test_postgresql_sin_driver_recibe_psycopg2(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@h:5432/cs")
    out = db._get_database_url()
    assert out.startswith("postgresql+psycopg2://"), out
    # Contrafactual: NO debe quedar el esquema pelado (el que crashea en SA 2.1).
    assert not out.startswith("postgresql://"), (
        "URL quedo sin driver explicito: reaparece el crash de SA 2.1"
    )
    print("[OK] postgresql:// -> postgresql+psycopg2:// (no queda pelado)")


def test_driver_explicito_psycopg2_idempotente(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg2://u:p@h:5432/cs")
    out = db._get_database_url()
    assert out == "postgresql+psycopg2://u:p@h:5432/cs", out
    print("[OK] postgresql+psycopg2:// idempotente")


def test_no_clobbea_otro_driver_explicito(monkeypatch):
    # Si alguien declara psycopg v3 a proposito, se respeta (no lo pisamos).
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h:5432/cs")
    out = db._get_database_url()
    assert out == "postgresql+psycopg://u:p@h:5432/cs", out
    print("[OK] driver explicito ajeno se respeta")


def test_sin_database_url_falla(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValueError):
        db._get_database_url()
    print("[OK] ValueError sin DATABASE_URL")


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
