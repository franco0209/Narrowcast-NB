import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = (ROOT / "config/oai/fix21.example.yaml").read_text()


def test_plan_fix21():
    with tempfile.TemporaryDirectory() as d:
        plan = Path(d) / "plan.yaml"
        env = dict(os.environ, RF_PLAN=str(plan), CAMPO_FIX21="1")
        for old, new in [("930000000", "931000000"), ("tx_gain: 0", "tx_gain: 2"),
                         ("120", "300"), ("band: 8", "band: 3"), ("999", "001"), ("", "")]:
            plan.write_text(PLAN.replace(old, new))
            result = subprocess.run([ROOT / "scripts/oai-enb-start.sh", "--validar-plan"], env=env)
            assert (result.returncode == 0) == (old == "")
        assert subprocess.run([ROOT / "scripts/rf-check.sh"], env=env).returncode != 0
