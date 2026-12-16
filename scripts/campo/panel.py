"""Puente local del panel para el X300. Un único trabajo y órdenes cerradas."""
import json
import os
import re
import signal
import socketserver
import subprocess as sp
import threading
import time
from collections import deque
from pathlib import Path
from shutil import disk_usage

ROOT = Path(__file__).resolve().parents[2]
SOCKET = ROOT / ".campo/control.sock"
PLAN = ROOT / "data/rf-plan.yaml"
SCRIPT = ROOT / "scripts/campo"
IMAGE = "narrowcast-nb/oai-nbiot:campo-8bb4c94"
ENV = dict(os.environ, MPREMOTE=str(Path.home()/".venv-esp/bin/mpremote"),
           OAI_IMAGE=IMAGE, FIX21_IMAGE=IMAGE, RF_PLAN="data/rf-plan.yaml", CAMPO_FIX21="1")
COMMANDS = {
    "host": ["pkexec", str(SCRIPT/"host-fix21.sh"), "--aplicar"],
    "core": ["scripts/campo/fix21.sh", "--nucleo"],
    "core_udp": ["scripts/campo/fix21.sh", "--nucleo"],
    "modem": ["scripts/campo/modem.sh", "preparar"],
    "scan": ["scripts/campo/barrido.sh"],
    "session": ["scripts/campo/fix21.sh", "--emitir"],
    "off": ["scripts/campo/modem.sh", "radio-off"],
}


def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def inventory():
    irq = re.findall(r"^\s*(\d+):.*\benp109s0\s*$", read("/proc/interrupts"), re.M)
    cpu = read(f"/proc/irq/{irq[0]}/effective_affinity_list") if len(irq) == 1 else ""
    net = read("/sys/class/net/enp109s0/operstate") == "up"
    buffers = all(int(read("/proc/sys/net/core/"+k) or 0) >= 33554432 for k in ("rmem_max", "wmem_max"))
    perf = all(read(f"/sys/devices/system/cpu/cpu{i}/cpufreq/scaling_governor") == "performance"
               for i in range(12, 16))
    ps = sp.check_output(["docker", "ps", "--format", "{{.Names}} {{.Image}}"], text=True, timeout=5)
    containers = dict(line.split(" ", 1) for line in ps.splitlines())
    core = {k: containers.get("nb-"+k, "").split(":")[-1] for k in ("mme", "pgwc", "pcrf")}
    cp2 = containers.get("nb-mme") == "narrowcast-nb/open5gs:campo-cp2"
    runtime = all(containers.get("nb-"+k) == "narrowcast-nb/open5gs:"+tag for k, tag in
                  [("mme","campo-cp2" if cp2 else "campo-cp1"), ("pgwc","campo-f290f6a"), ("pcrf","campo-f290f6a")])
    if runtime:
        # La etiqueta de imagen por sí sola no confirma el PLMN ni la configuración NB-IoT.
        mme = sp.run(["docker", "exec", "nb-mme", "cat", "/etc/open5gs/mme.yaml"],
                     text=True, timeout=5, capture_output=True)
        runtime = mme.returncode == 0 and all(k in mme.stdout for k in
                  ("mcc: 999, mnc: 70", "s1u_data: true", "0xe00"))
    return dict(cp2=cp2, irq=irq, cpu=cpu, net=net, perf=perf, buffers=buffers, core=core,
                hostOK=cpu=="8" and net and perf and buffers, coreOK=runtime,
                usb=os.access("/dev/ttyACM0", os.R_OK | os.W_OK), ram=disk_usage("/dev/shm").free//2**20,
                tx="nb-enb-nbiot" in containers, lab="nb-oai-lab" in containers)


def plan(body):
    who = body.get("who", "").strip()
    if not re.fullmatch(r"[\w .,'áéíóúÁÉÍÓÚñÑ/()-]{3,90}", who) or not body.get("authorized") is True:
        raise ValueError("Confirma el permiso vigente e indica quién lo autorizó.")
    mode = body.get("mode")
    if mode not in ("cable", "antena"):
        raise ValueError("Selecciona la conexión.")
    att = body.get("attenuation")
    if mode == "cable" and (type(att) is not int or not 60 <= att <= 120):
        raise ValueError("Comprueba el atenuador de al menos 60 dB.")
    data = read(ROOT/"config/oai/fix21.example.yaml")
    if not data:
        raise ValueError("Falta la plantilla de campo.")
    values = {"modo": mode, "atenuacion_db": att if mode == "cable" else 0,
              "antena_autorizada": "si" if mode == "antena" else "no",
              "autorizado_por": who + time.strftime(" %Y-%m-%d"), "portadora_libre": "si"}
    for key, value in values.items():
        data = re.sub("^"+key+":.*$", f"{key}: {value}", data, flags=re.M)
    return data+"\n"


class Controller:
    def __init__(self):
        self.lock = threading.RLock()
        self.job = self.last = self.error = ""
        self.process = None
        self.log = deque(maxlen=35)
        self.metrics = set()
        self.scan = self.started = self.tx_start = 0
        self.host = self.modem = self.cancel = False
        self.cp2 = self.udp = False

    def status(self):
        info = inventory()
        with self.lock:
            return dict(info, job=self.job, last=self.last, error=self.error, log=list(self.log),
                        metrics=sorted(self.metrics), scan=max(0, int(self.scan-time.monotonic())), started=self.started,
                        txStart=self.tx_start, host=self.host, modem=self.modem, stopping=self.cancel)

    def start(self, action, body):
        with self.lock:
            if action == "stop":
                if self.job != "session":
                    raise ValueError("No hay una sesión de campo en curso.")
                self.cancel = True
                if self.process:
                    self.terminate()
                return
            if action not in COMMANDS or self.job:
                raise ValueError("Acción no disponible o equipo ocupado.")
            info = inventory()
            if action != "off" and (info["tx"] or info["lab"]):
                raise ValueError("Detén el eNB activo antes de preparar el equipo.")
            if action == "session":
                if body.get("confirm") != "EMITIR" or self.scan <= time.monotonic():
                    raise ValueError("Se necesita un barrido libre reciente y confirmación.")
                if not (self.modem and self.host and info["usb"] and info["hostOK"] and info["coreOK"] and info["ram"] >= 1024):
                    raise ValueError("Revisa las comprobaciones del equipo antes de emitir.")
                self.cp2 = info.get("cp2", False)
                self.udp = body.get("udp") is True
                if self.udp and not self.cp2:
                    raise ValueError("Aplica primero el núcleo CP2 para probar UDP.")
                contents = plan(body)
                tmp = PLAN.with_suffix(".new")
                tmp.write_text(contents)
                tmp.replace(PLAN)
            self.job, self.started = action, time.time()
            self.error, self.cancel, self.tx_start, self.scan = "", False, 0, 0
            self.log.clear()
            self.metrics.clear()
            if action == "host":
                self.host = False
            if action in ("host", "modem", "off"):
                self.modem = False
            threading.Thread(target=self.run, args=(action,), daemon=True).start()

    def timeout(self, process):
        with self.lock:
            if self.process is process and process.poll() is None:
                self.terminate()

    def terminate(self):
        try:
            os.killpg(self.process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass

    def line(self, line):
        # No reenviar respuestas de identidad, volcados de Docker ni líneas NAS.
        if re.search(r"^(PASS |FAIL |NOTA |ABORTADO|ERROR|ALERTA|eNB \||Módem \||\d\d:\d\d:\d\d |enp109s0 IRQ|CPU 1[2-5] |>> AT\+(CFUN|CMNB|CBANDCFG|CNBS|NCELLLOCK)|.* -> (LIBRE|OCUPADO)$)", line):
            self.log.append(re.sub(r"\d{10,}", "•••", line[:180]))
        if line.startswith("eNB | "):
            self.metrics.add(line[6:60])
        if re.search(r"Módem \| CEREG [15]$", line):
            self.metrics.add("CEREG")
        if "inicio de emisión" in line:
            self.tx_start = time.time()

    def run(self, action):
        timer = None
        try:
            with self.lock:
                if self.cancel:
                    return
                env = ENV.copy()
                env["NB_CP2"] = "1" if action == "core_udp" or (action == "session" and self.cp2) else "0"
                env["NB_UDP"] = "1" if action == "session" and self.udp else "0"
                if action == "scan":
                    env["RF_PLAN"] = "config/oai/fix21.example.yaml"
                self.process = sp.Popen(COMMANDS[action], cwd=ROOT, env=env, start_new_session=True,
                                        text=True, errors="replace", stdout=sp.PIPE, stderr=sp.STDOUT)
                timer = threading.Timer(480 if action=="session" else 150, self.timeout, args=(self.process,))
                timer.start()
            output = []
            for line in self.process.stdout:
                output.append(line)
                with self.lock:
                    self.line(line.strip())
            code = self.process.wait()
            text = "".join(output)
            if self.cancel:
                self.log.append("Parada solicitada desde el panel.")
            elif code:
                self.error = {"scan": "Canal ocupado o captura fallida. Revisa el X300.",
                              "host": "No se aplicaron los ajustes. Revisa el diálogo de Ubuntu en labs.",
                              "core": "No se pudo aplicar el núcleo. Revisa las imágenes y el plan de campo.",
                              "modem": "El módem no respondió. Revisa el puerto y la alimentación."}.get(action, "Operación interrumpida. Revisa el diagnóstico.")
            elif action == "scan" and "-> LIBRE" in text:
                self.scan = time.monotonic()+120
            elif action == "host":
                self.host = True
            elif action in ("modem", "off"):
                if "+CFUN: 0" not in text or "ERROR" in text:
                    self.error = "No se confirmó el apagado del módem (CFUN 0)."
                elif action == "modem":
                    self.modem = "+CMNB: 2" in text and bool(re.search(r'(?i)"NB-IOT",\s*8\b', text))
                    if not self.modem:
                        self.error = "El módem no confirmó NB-IoT en B8."
        except (OSError, sp.SubprocessError):
            self.error = "No se pudo ejecutar la acción local."
        finally:
            if timer:
                timer.cancel()
            if action == "session":
                self.shutdown()
            with self.lock:
                self.last, self.job, self.process, self.cancel = action, "", None, False

    def shutdown(self):
        self.modem = False
        try:
            sp.run(["docker", "stop", "-t", "2", "nb-enb-nbiot"], timeout=12, capture_output=True)
            if inventory()["tx"]:
                raise ValueError()
            with self.lock:
                self.log.append("eNB detenido.")
        except (OSError, ValueError, sp.SubprocessError):
            self.error = "Alerta de apagado del eNB. Comprueba el X300 de inmediato."
        try:
            r = sp.run(COMMANDS["off"], env=ENV, timeout=25, text=True, capture_output=True)
            if "+CFUN: 0" not in r.stdout:
                raise ValueError()
            with self.lock:
                self.log.append("Módem apagado · CFUN 0")
        except (OSError, ValueError, sp.SubprocessError):
            self.error += " Apagado del módem sin confirmar. Revisa el equipo."
        try:
            PLAN.write_text(re.sub("^portadora_libre:.*$", "portadora_libre: no", read(PLAN), flags=re.M)+"\n")
        except OSError:
            self.error += " Revisa el plan RF."


control = Controller()


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(10)
        try:
            body = json.loads(self.rfile.readline(2048))
            action = body["action"]
            if action != "status":
                control.start(action, body)
            answer = control.status()
        except ValueError as e:
            answer = {"detail": str(e)}
        except Exception:
            answer = {"detail": "No se pudo consultar el equipo. Comprueba Docker en labs."}
        self.wfile.write(json.dumps(answer).encode()+b"\n")


if __name__ == "__main__":
    os.chdir(ROOT)
    os.umask(0o077)
    SOCKET.parent.mkdir(exist_ok=True, mode=0o700)
    SOCKET.unlink(missing_ok=True)
    with socketserver.ThreadingUnixStreamServer(str(SOCKET), Handler) as server:
        server.serve_forever()
