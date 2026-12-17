"""
Contrafactual anti-gemelo: el fallback VCM del MCP (VCM_DIRECTIVES_FALLBACK)
no debe driftear del canon de la tabla graph_vcmdirective, que la copia Django
(concept-sediment/graph/humandato_queries.py) espeja.

Modo de falla que caza: el min_weight de "name es identificador" habia quedado
en 2.0 aqui contra 1.0 en el gemelo Django. Latente (ambos repos leen la tabla),
pero bite en el path de FALLBACK (deploy fuera de orden / tabla sin migrar): ahi
cs_get_alerts exigiria w>=2.0 y ladraria falso positivo donde detect_fractures no.

No toca DB: db.py usa engine lazy, importar humandato_queries no conecta.
Patron: script con prints + asserts (como test_smoke_exclusion_mcp.py), no pytest.
Correr: venv/Scripts/python.exe test_vcm_fallback_sync.py
"""
import sys

from humandato_queries import VCM_DIRECTIVES_FALLBACK

# Canon = valores de la tabla graph_vcmdirective, espejados por la copia Django
# (concept-sediment/graph/humandato_queries.py::VCM_DIRECTIVES, leido 2026-12-17).
# Si la tabla cambia, se actualiza aqui Y en ambas copias del fallback.
EXPECTED_MIN_WEIGHT = {
    "emoji": 1.0,
    "stdout.flush": 0.7,
    "git push": 1.0,
    "3 intentos": 1.0,
    "delete()": 0.3,
    "name es identificador": 1.0,
    "veredicto adjudicado": 1.0,
    "YAML": 0.7,
    "catalogo": 0.3,
}


def check(directives):
    """Devuelve lista de desajustes (vacia = OK). Mide nombres y min_weight."""
    problems = []
    got = {d["name"]: d["min_weight"] for d in directives}

    faltan = set(EXPECTED_MIN_WEIGHT) - set(got)
    sobran = set(got) - set(EXPECTED_MIN_WEIGHT)
    if faltan:
        problems.append(f"faltan vacunas en el fallback: {sorted(faltan)}")
    if sobran:
        problems.append(f"vacunas inesperadas en el fallback: {sorted(sobran)}")

    for name, expected in EXPECTED_MIN_WEIGHT.items():
        if name in got and got[name] != expected:
            problems.append(
                f"min_weight drift en '{name}': fallback={got[name]} "
                f"!= canon={expected}"
            )
    return problems


def main():
    # 1) Auto-verificacion (verde_que_no_mide): plantar el drift historico y
    #    confirmar que el check LADRA. Si no ladra, el check no mide nada.
    planted = [dict(d) for d in VCM_DIRECTIVES_FALLBACK]
    for d in planted:
        if d["name"] == "name es identificador":
            d["min_weight"] = 2.0  # el drift que vivia latente
    if not check(planted):
        print("[FAIL] el contrafactual NO ladra ante el drift plantado (2.0): "
              "el check no mide. Abortando.")
        return 1

    # 2) El caso real: el fallback vivo NO debe driftear.
    problems = check(VCM_DIRECTIVES_FALLBACK)
    if problems:
        print("[FAIL] drift en VCM_DIRECTIVES_FALLBACK:")
        for p in problems:
            print(f"  - {p}")
        return 1

    print(f"[OK] VCM_DIRECTIVES_FALLBACK sin drift ({len(VCM_DIRECTIVES_FALLBACK)}"
          f" vacunas; min_weight == canon Django/tabla).")
    print("[OK] auto-verificacion: el check ladra ante el drift plantado (2.0).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
