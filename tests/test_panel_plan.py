"""El panel guarda el plan RF sin borrar la red ni cambiar los valores que leen los scripts.

Necesita las dependencias del panel; fuera de su imagen se omite. Dentro de ella:
  docker run --rm -v "$PWD":/repo:ro -e APP_DIR=/app narrowcast-nb/app:local python -m unittest /repo/tests/test_panel_plan.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = TMP.name
os.environ["RF_CHECK_SCRIPT"] = str(ROOT / "scripts/rf-check.sh")
sys.path.insert(0, os.environ.get("APP_DIR", str(ROOT / "app")))
try:
    import main
except Exception as e:  # sin fastapi/docker o sin los estáticos compilados
    main = None
    SKIP = f"panel no importable aquí: {e}"

FIELD = """# plan de campo
band: 8
earfcn: 3600
dl_freq_hz: 930000000
ul_freq_hz: 885000000
tx_gain: 10          # subir de a poco
modo: antena
atenuacion_db: 60
duracion_max_s: 300
portadora_libre: no # tras el barrido
antena_autorizada: sí
autorizado_por: "Ing. Pérez: 2026-12-13"
mcc: "999"
mnc: "70"
n_rb_dl: 25
"""


def script_get(plan: Path, key: str) -> str:
    """El mismo get() de scripts/oai-enb-start.sh."""
    sed = "s/^%s:[[:space:]]*\"\\{0,1\\}\\([^\"#]*\\)\"\\{0,1\\}[[:space:]]*\\(#.*\\)\\{0,1\\}$/\\1/p" % key
    out = subprocess.run(["sed", "-n", sed, str(plan)], capture_output=True, text=True).stdout
    return out.splitlines()[0].strip() if out else ""


@unittest.skipIf(main is None, "" if main else SKIP)
class PanelPlan(unittest.TestCase):
    def setUp(self):
        main.PLAN_FILE.write_text(FIELD, encoding="utf-8")

    def test_lee_texto_literal(self):
        p = main.read_plan()
        self.assertEqual(p["portadora_libre"], "no")          # YAML daba "False"
        self.assertEqual((p["mcc"], p["mnc"], p["n_rb_dl"]), ("999", "70", "25"))
        self.assertEqual(p["autorizado_por"], "Ing. Pérez: 2026-12-13")

    def test_guardar_conserva_red_y_comentarios(self):
        plan = main.read_plan()
        plan.update(tx_gain="12", mcc="001", mnc="01")      # el panel no edita la red aunque la reciba
        main.radio_plan_put(plan)
        text = main.PLAN_FILE.read_text(encoding="utf-8")
        f = main.PLAN_FILE
        self.assertEqual((script_get(f, "mcc"), script_get(f, "mnc"), script_get(f, "n_rb_dl")), ("999", "70", "25"))
        self.assertEqual(script_get(f, "tx_gain"), "12")
        self.assertEqual(script_get(f, "portadora_libre"), "no")
        self.assertIn("# subir de a poco", text)
        self.assertIn("# plan de campo", text)
        self.assertEqual(main.read_plan()["autorizado_por"], "Ing. Pérez: 2026-12-13")

    def test_plan_nuevo(self):
        main.PLAN_FILE.unlink()
        main.radio_plan_put({k: "" for k in main.PLAN_KEYS} | {"band": "8"})
        self.assertEqual(main.read_plan()["band"], "8")


if __name__ == "__main__":
    unittest.main()
