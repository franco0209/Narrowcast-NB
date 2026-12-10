"""Caracterizacion del validador (scripts/validate.sh): el check "Attach completo" debe exigir el mensaje de CIERRE
('Attach complete'), no el de inicio ('Attach request'). Las lineas de ejemplo son reales del MME de Open5GS v2.7.5.
Los patrones se leen del propio script, para que el test vigile lo que realmente se ejecuta."""
import pathlib, re, subprocess
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
SCRIPT = (ROOT / "scripts" / "validate.sh").read_text()
OLD_ATTACH_RE = "Attach complete|Attach request"          # patron original (scripts/validate.sh:12 antes de la correccion)

def grep_q(regex, fixture):
    return subprocess.run(["grep", "-Eq", regex, str(FIX / fixture)]).returncode == 0

def script_regex(var):
    m = re.search(rf"^{var}='([^']*)'", SCRIPT, re.M)
    assert m, f"scripts/validate.sh no define {var}"
    return m.group(1)

def test_caracterizacion_patron_original_da_falso_positivo():
    """Documenta el defecto: con solo 'Attach request' el patron antiguo daba el registro por completo."""
    assert grep_q(OLD_ATTACH_RE, "mme_solo_attach_request.log")

def test_attach_completo_no_se_cumple_con_solo_attach_request():
    assert not grep_q(script_regex("ATTACH_DONE_RE"), "mme_solo_attach_request.log")

def test_attach_completo_se_cumple_con_attach_complete():
    assert grep_q(script_regex("ATTACH_DONE_RE"), "mme_attach_completo.log")

def test_s1_setup_patron_sigue_igual():
    assert script_regex("S1_SETUP_RE") == "eNB-S1 accepted|S1-Setup"
