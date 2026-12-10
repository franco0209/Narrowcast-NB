import hashlib, json, os, subprocess, sys, time
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
HOST = os.environ.get("MME_HOST", "10.44.0.10")
UE_FILE = os.environ.get("UE_FILE", os.path.join(os.path.dirname(__file__), "..", ".secrets", "tc_ue.json"))
_HERE = os.path.dirname(os.path.realpath(__file__))
EVID_ROOT = os.path.expanduser(os.environ.get("EVID_ROOT", os.path.join(_HERE, "..", "resultados")))   # un JSON por caso y destino
LAB_DIR = os.path.expanduser(os.environ.get("NARROWCAST_DIR", os.path.join(_HERE, "..", "..")))          # raiz de Narrowcast-NB
CFG = os.path.join(LAB_DIR, "config", "open5gs", "mme.yaml")

class GapAssertion(AssertionError):
    """El MME NO cumple un requisito (brecha). Distinta de BenchError, que es un fallo del banco."""

def _sh(*a): return subprocess.run(a, capture_output=True, text=True).stdout.strip()

TARGET = os.environ.get("TARGET", "upstream")          # upstream | fork-baseline | fork-psm-off | fork
GAP_EXPECTED = TARGET in ("upstream", "fork-baseline", "fork-psm-off")    # sin PSM activo: la brecha debe seguir presente
EVID = os.path.join(EVID_ROOT, TARGET)
IMAGE = os.environ.get("UPSTREAM_IMAGE", "narrowcast-nb/open5gs-upstream:local")   # Open5GS ORIGINAL (referencia del destino upstream)

def _binary_sha(): return _sh("docker", "exec", "nb-mme", "sha256sum", "/usr/local/bin/open5gs-mmed").split()[0]
def _image_binary_sha():
    return _sh("docker", "run", "--rm", "--entrypoint", "sha256sum", IMAGE, "/usr/local/bin/open5gs-mmed").split()[0]

@pytest.fixture(scope="session")
def target():
    sha, orig = _binary_sha(), _image_binary_sha()
    if TARGET == "upstream" and sha != orig:
        raise RuntimeError(f"TARGET=upstream pero el binario en ejecucion ({sha[:12]}) no es el de la imagen ({orig[:12]})")
    if TARGET != "upstream" and sha == orig:
        raise RuntimeError(f"TARGET={TARGET} pero el MME en ejecucion es el binario original de la imagen")
    fork = {}
    if TARGET != "upstream":
        g = lambda *a: _sh("git", "-C", os.path.expanduser(os.environ.get("FORK_SRC", "~/nbiot/open5gs")), *a)   # clon del fork, para anotar su commit
        fork = {"fork_commit": g("rev-parse", "HEAD"), "fork_dirty": bool(g("status", "--porcelain", "--untracked-files=no"))}
    t = {"mmed_sha256": sha, "mmed_original_sha256": orig, **fork,
         "mme_yaml_in_container_sha256": _sh("docker", "exec", "nb-mme", "sha256sum", "/etc/open5gs/mme.yaml").split()[0],"container": "nb-mme", "image_id": _sh("docker", "inspect", "--format", "{{.Image}}", "nb-mme"),
         "version": _sh("docker", "exec", "nb-mme", "open5gs-mmed", "-v"),
         "mme_yaml_sha256": hashlib.sha256(open(CFG, "rb").read()).hexdigest(),
         "smfd_sha256": _sh("docker", "exec", "nb-pgwc", "sha256sum", "/usr/local/bin/open5gs-smfd").split()[0],
         "target": TARGET}
    os.makedirs(EVID, exist_ok=True)
    return t

def mme_log_since(n_before):
    out = subprocess.run(["docker", "logs", "nb-mme"], capture_output=True, text=True)
    lines = (out.stdout + out.stderr).replace("\x1b[", "\x00[").splitlines()
    import re
    return [re.sub(r"\x00\[[0-9;]*m", "", l) for l in lines[n_before:]]

def mme_log_len():
    out = subprocess.run(["docker", "logs", "nb-mme"], capture_output=True, text=True)
    return len((out.stdout + out.stderr).splitlines())

def save(case, target, payload):
    d = {"case": case, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **target, **payload}
    json.dump(d, open(os.path.join(EVID, f"{case}.json"), "w"), indent=1, ensure_ascii=False)


@pytest.fixture(autouse=True)
def settle_after_test():
    """Pausa tras cada test: el MME/SGW terminan de borrar la sesion anterior antes de que el siguiente test haga Attach con el mismo IMSI
    (los tests de UE inactivo cierran la conexion sin Detach). Sin esto aparecian fallos intermitentes ajenos a los requisitos."""
    yield
    time.sleep(1.5)
