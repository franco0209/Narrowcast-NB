"""Narrowcast-NB: panel de control (guía, radio, dispositivo, núcleo)."""
import asyncio
import csv
import json
import os
import re
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import docker
import markdown
import paho.mqtt.client as mqtt
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pymongo import MongoClient

import labcap

os.umask(0)  # los archivos de data/ quedan editables desde el host

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
GUIDE_DIR = Path(os.environ.get("GUIDE_DIR", "/guide"))
CHECK_SCRIPT = os.environ.get("RF_CHECK_SCRIPT", "/project/scripts/rf-check.sh")
RADIO_CONTAINER = os.environ.get("RADIO_CONTAINER", "nb-enb-nbiot")
MQTT_HOST = os.environ.get("MQTT_HOST", "mosquitto")
MQTT_USER = os.environ.get("MQTT_USER", "")
MQTT_PASS = os.environ.get("MQTT_PASS", "")
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://mongo:27017/open5gs")
PLAN_FILE = DATA_DIR / "rf-plan.yaml"
SESSIONS_CSV = DATA_DIR / "logs" / "rf-sessions.csv"
PLAN_KEYS = ["band", "earfcn", "dl_freq_hz", "ul_freq_hz", "tx_gain", "modo", "atenuacion_db",
             "duracion_max_s", "portadora_libre", "antena_autorizada", "autorizado_por"]
NET_KEYS = ["mcc", "mnc", "n_rb_dl"]   # los usa oai-enb-start.sh; el panel los muestra, no los edita

app = FastAPI(title="Narrowcast-NB")
loop: asyncio.AbstractEventLoop
listeners: set = set()


@app.on_event("startup")
async def startup():
    global loop
    loop = asyncio.get_running_loop()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # RF apagada por defecto: si el eNB quedó encendido de una sesión anterior, se apaga.
    try:
        c = docker.from_env().containers.get(RADIO_CONTAINER)
        if c.status == "running":
            c.stop(timeout=10)
            log_session("reinicio del panel", 0, "apagado al iniciar el panel")
    except Exception:
        pass
    start_mqtt()
    threading.Thread(target=lab_bridge, name="lab-bridge", daemon=True).start()
    threading.Thread(target=oai_watchdog, name="oai-watchdog", daemon=True).start()
    threading.Thread(target=radio_watchdog, name="radio-watchdog", daemon=True).start()
    threading.Thread(target=capture_loop, name="capture", daemon=True).start()


def broadcast(event: dict):
    for q in list(listeners):
        loop.call_soon_threadsafe(q.put_nowait, event)


@app.get("/api/stream")
async def stream():
    q: asyncio.Queue = asyncio.Queue()
    listeners.add(q)

    async def gen():
        try:
            yield f"data: {json.dumps({'type': 'hello', 'radio': radio_state(), 'devices': devices_view()})}\n\n"
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {json.dumps(ev)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            listeners.discard(q)

    return StreamingResponse(gen(), media_type="text/event-stream")


# ----------------------------------------------------------------- Guía
def guide_files():
    return sorted(GUIDE_DIR.glob("*.md")) if GUIDE_DIR.exists() else []


@app.get("/api/guide")
def guide_list():
    out = []
    for f in guide_files():
        m = re.search(r"^#\s+(.+)$", f.read_text(encoding="utf-8"), re.M)
        out.append({"id": f.stem, "title": m.group(1) if m else f.stem})
    return out


@app.get("/api/guide/{gid}")
def guide_get(gid: str):
    for f in guide_files():
        if f.stem == gid:
            return {"id": gid, "html": markdown.markdown(f.read_text(encoding="utf-8"),
                                                          extensions=["fenced_code", "tables"])}
    raise HTTPException(404, "guía no encontrada")


# ---------------------------------------------------------------- Radio
radio = {"running": False, "started": None, "deadline": None, "timer": None, "last_stop": ""}
radio_lock = threading.Lock()


FIELD_SOCKET = os.environ.get("FIELD_SOCKET")


def field_request(action, body=None):
    if not FIELD_SOCKET:
        raise HTTPException(409, "El perfil de campo no está activo.")
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(8)
            client.connect(FIELD_SOCKET)
            client.sendall(json.dumps({**(body or {}), "action": action}).encode()+b"\n")
            reply = json.loads(client.makefile("rb").readline(65536))
    except (OSError, ValueError):
        raise HTTPException(503, "Sin conexión con el servicio de campo de labs.")
    if "detail" in reply:
        raise HTTPException(409, reply["detail"])
    return reply


@app.get("/api/campo")
def field_get():
    if not FIELD_SOCKET:
        return {"enabled": False}
    return {"enabled": True, **field_request("status")}


@app.post("/api/campo/{action}")
def field_action(action: str, request: Request, body: dict):
    # Solo solicitudes JSON de la propia interfaz, sin comandos ni rutas del cliente.
    if request.headers.get("X-Narrowcast") != "campo" or request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        raise HTTPException(403, "Usa el panel local de campo.")
    if action not in {"core", "core_udp", "host", "modem", "off", "scan", "session", "stop"}:
        raise HTTPException(404, "Acción desconocida")
    if len(json.dumps(body)) > 1500:
        raise HTTPException(400, "Solicitud demasiado larga")
    return {"enabled": True, **field_request(action, body)}


@app.get("/api/campo/history")
def field_history():
    rows = []
    for path in sorted((DATA_DIR/"campo").glob("sesion-????????-??????"), reverse=True)[:100]:
        if not re.fullmatch(r"sesion-\d{8}-\d{6}", path.name):
            continue
        try:
            d = json.loads((path/"diagnostico.json").read_text())
        except (OSError, ValueError):
            continue
        modem = bool({1, 5}.intersection(d.get("estados", [])))
        mme = d.get("attach") == "complete"
        first = ip = None
        if modem:
            try:
                with (path/"modem.log").open(errors="replace") as logfile:
                    sample = logfile.read(256 * 1024)
                when = re.search(r"(?m)^(\d+) .*?\+CEREG:\s*2,[15]\b", sample)
                address = re.search(r"\+CGPADDR:\s*\d+,(10\.58\.0\.\d{1,3})\b", sample)
                first = int(when[1]) if when else None
                ip = address[1] if address else None
            except OSError:
                pass
        udp = None
        if (path/"udp.log").is_file():
            receipt = (path/"udp.log").read_text(errors="replace").splitlines()
            forwarded = (path/"mme.log").is_file() and "NB probe: ESM DATA TRANSPORT forwarded" in (path/"mme.log").read_text(errors="replace")
            local = (path/"modem.log").is_file() and "UDP aceptado por modem" in (path/"modem.log").read_text(errors="replace")
            udp = dict(local=local, forwarded=forwarded,
                       delivered=bool(modem and mme and ip and forwarded and "RECEIVED "+ip in receipt))
        rows.append(dict(udp=udp, id=path.name[7:], modem=modem, mme=mme, seconds=d.get("duracion_s"),
                         first=first, ip=ip,
                         status=d.get("estado"), hint=d.get("accion"), stage=d.get("hito"),
                         events=d.get("eventos"), warnings=d.get("avisos", [])))
    return rows


def radio_state():
    return {"running": radio["running"], "started": radio["started"], "deadline": radio["deadline"], "last_stop": radio["last_stop"]}


def _plan_split(rest: str):
    """Separa «valor  # comentario» como los scripts (rf-check.sh, oai-enb-start.sh): texto literal, sin YAML
    (YAML convierte «no» en False y «01» en 1). Devuelve (valor sin comillas, comentario con su #)."""
    rest = rest.strip()
    if rest.startswith('"') and rest.find('"', 1) > 0:
        end = rest.find('"', 1)
        value, tail = rest[1:end], rest[end + 1:]
    else:
        i = rest.find("#")
        value, tail = (rest[:i], rest[i:]) if i >= 0 else (rest, "")
    i = tail.find("#")
    return value.strip(), (tail[i:] if i >= 0 else "")


def read_plan() -> dict:
    vals = {}
    if PLAN_FILE.exists():
        for line in PLAN_FILE.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^([a-z_]+):(.*)$", line)
            if m and m.group(1) not in vals:
                vals[m.group(1)] = _plan_split(m.group(2))[0]
    return {k: vals.get(k, "") for k in PLAN_KEYS + NET_KEYS}


def run_checks() -> dict:
    env = {**os.environ, "RF_PLAN": str(PLAN_FILE)}
    p = subprocess.run(["bash", CHECK_SCRIPT], capture_output=True, text=True, env=env)
    checks = []
    for line in p.stdout.splitlines():
        m = re.match(r"^(PASS|FAIL)\s+(.*)$", line)
        if m:
            checks.append({"ok": m.group(1) == "PASS", "text": m.group(2)})
    return {"ok": p.returncode == 0, "checks": checks}


def log_session(result: str, real_s: float, note: str = ""):
    SESSIONS_CSV.parent.mkdir(parents=True, exist_ok=True)
    plan = read_plan()
    new = not SESSIONS_CSV.exists()
    with SESSIONS_CSV.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["inicio_utc", "banda", "earfcn", "modo", "tx_gain", "duracion_max_s",
                        "duracion_real_s", "codigo", "resultado"])
        start = radio["started"] or time.time()
        w.writerow([datetime.fromtimestamp(start, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    plan["band"], plan["earfcn"], plan["modo"], plan["tx_gain"], plan["duracion_max_s"],
                    round(real_s), "panel", f"{result} {note} (red {plan['mcc'] or '001'}/{plan['mnc'] or '01'})".replace("  ", " ")])


def stop_radio(reason: str, ended: Optional[float] = None):
    """ended: cuándo terminó de verdad el eNB (si se detuvo solo); por defecto, ahora."""
    with radio_lock:
        was_running = radio["running"]
        if radio["timer"]:
            radio["timer"].cancel()
        try:
            docker.from_env().containers.get(RADIO_CONTAINER).stop(timeout=10)
        except Exception:
            pass
        if was_running:
            start = radio["started"] or time.time()
            log_session(reason, max(0.0, (ended or time.time()) - start))
            radio["last_stop"] = reason
        radio.update(running=False, started=None, deadline=None, timer=None)
    broadcast({"type": "radio", "radio": radio_state(), "reason": reason})


def _docker_ts(s: str) -> Optional[float]:
    """«2026-12-13T21:14:57.606077592Z» (Docker da nanosegundos) → segundos UNIX."""
    try:
        return datetime.fromisoformat(s[:19] + "+00:00").timestamp() + float("0." + (s[20:26].rstrip("Z") or "0"))
    except ValueError:
        return None


def radio_watchdog():
    """Si el eNB se detiene solo (sin USRP, error de radio, fallo de OAI) mientras el panel lo da por encendido, la radio
    pasa a apagada con el motivo y la sesión se registra con la duración real del contenedor."""
    while True:
        time.sleep(3)
        if not radio["running"]:
            continue
        try:
            c = docker.from_env().containers.get(RADIO_CONTAINER)
            if c.status == "running":
                continue
            st = c.attrs.get("State", {})
            lines = [l.strip() for l in ANSI.sub("", c.logs(tail=40).decode("utf-8", "replace")).splitlines() if l.strip()]
            why = next((l for l in reversed(lines) if re.search(r"No USRP|cannot initialize|ERROR|error|Assertion|Segmentation", l)),
                       lines[-1] if lines else "")
            why = "sin USRP" if "No USRP" in why or "cannot initialize rf" in why else why[:140]
            stop_radio(f"el eNB se detuvo solo (código {st.get('ExitCode', '?')}): {why}".rstrip(": "),
                       _docker_ts(st.get("FinishedAt", "")))
        except docker.errors.NotFound:
            stop_radio("el contenedor del eNB desapareció")
        except Exception:
            pass


@app.get("/api/radio")
def radio_get():
    return {"plan": read_plan(), "check": run_checks(), "radio": radio_state(), "container": RADIO_CONTAINER}


@app.put("/api/radio/plan")
def radio_plan_put(plan: dict):
    if FIELD_SOCKET:
        raise HTTPException(409, "Usa el perfil de campo X300 en Radio.")
    if radio["running"]:
        raise HTTPException(409, "No se puede editar el plan mientras se transmite")
    # Solo se reescriben las líneas de PLAN_KEYS; la red (NET_KEYS), otras claves y los comentarios quedan como estaban.
    lines = PLAN_FILE.read_text(encoding="utf-8").splitlines() if PLAN_FILE.exists() else []
    for k in PLAN_KEYS:
        if k not in plan:
            continue
        v = str(plan.get(k, "")).strip().replace("\n", " ")
        if v and re.search(r"[:#\"]", v):
            v = '"' + v.replace('"', "'") + '"'
        for i, line in enumerate(lines):
            if line.startswith(k + ":"):
                comment = _plan_split(line[len(k) + 1:])[1]
                lines[i] = f"{k}: {v}" + (f"  {comment}" if comment else "")
                break
        else:
            lines.append(f"{k}: {v}")
    PLAN_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return radio_get()


class StartReq(BaseModel):
    confirm: str


@app.post("/api/radio/start")
def radio_start(req: StartReq):
    if FIELD_SOCKET:
        raise HTTPException(409, "Usa el perfil de campo X300 en Radio.")
    if req.confirm.strip().upper() != "EMITIR":
        raise HTTPException(400, 'Escribe EMITIR para confirmar')
    if radio["running"]:
        raise HTTPException(409, "Ya se está transmitiendo")
    chk = run_checks()
    if not chk["ok"]:
        raise HTTPException(409, {"msg": "El plan RF no cumple las reglas", "check": chk})
    try:
        c = docker.from_env().containers.get(RADIO_CONTAINER)
    except docker.errors.NotFound:
        raise HTTPException(404, f"El contenedor del eNB ({RADIO_CONTAINER}) no existe todavía: "
                                 "falta configurar el eNB de la Fase 3")
    dur = int(read_plan()["duracion_max_s"])
    with radio_lock:
        c.start()
        now = time.time()
        radio.update(running=True, started=now, deadline=now + dur, last_stop="")
        t = threading.Timer(dur, stop_radio, args=("cortado por límite de tiempo",))
        t.daemon = True
        t.start()
        radio["timer"] = t
    broadcast({"type": "radio", "radio": radio_state()})
    return radio_state()


@app.post("/api/radio/stop")
def radio_stop():
    if FIELD_SOCKET:
        try:
            field_request("stop")
        except HTTPException:
            pass
    stop_radio("detenido a mano")
    return radio_state()


@app.get("/api/radio/sessions")
def radio_sessions():
    if not SESSIONS_CSV.exists():
        return []
    with SESSIONS_CSV.open() as f:
        return list(csv.DictReader(f))[-50:][::-1]


# ---------------------------------------------------------- Dispositivo
devices: dict = {}
mqttc: Optional[mqtt.Client] = None


def dev(did: str) -> dict:
    return devices.setdefault(did, {"online": False, "seen": None, "last": {}, "history": deque(maxlen=120)})


def devices_view():
    return {k: {"online": v["online"], "seen": v["seen"], "last": v["last"], "history": list(v["history"])}
            for k, v in devices.items()}


def on_connect(client, userdata, flags, rc, props=None):
    client.subscribe("nb/+/telemetry")
    client.subscribe("nb/+/status")


def on_message(client, userdata, msg):
    parts = msg.topic.split("/")
    if len(parts) != 3:
        return
    _, did, kind = parts
    d = dev(did)
    now = time.time()
    try:
        payload = msg.payload.decode()
        if kind == "status":
            d["online"] = payload.strip().lower() == "online"
            d["seen"] = now
            broadcast({"type": "status", "device": did, "online": d["online"], "seen": now})
        elif kind == "telemetry":
            data = json.loads(payload)
            data["ts"] = now
            d["online"], d["seen"], d["last"] = True, now, data
            d["history"].append(data)
            broadcast({"type": "telemetry", "device": did, "data": data})
    except Exception:
        pass


def start_mqtt():
    global mqttc
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="nb-panel")
    if MQTT_USER:
        c.username_pw_set(MQTT_USER, MQTT_PASS)
    c.on_connect, c.on_message = on_connect, on_message
    c.reconnect_delay_set(1, 10)
    c.connect_async(MQTT_HOST, 1883)
    c.loop_start()
    mqttc = c


@app.get("/api/mqtt")
def mqtt_status():
    """¿El panel está conectado al broker?"""
    return {"connected": bool(mqttc and mqttc.is_connected()), "broker": f"{MQTT_HOST}:1883"}


@app.get("/api/devices")
def devices_get():
    return devices_view()


class Cmd(BaseModel):
    led: Optional[bool] = None
    interval_s: Optional[int] = None
    pump: Optional[bool] = None            # nodo de riego: bomba (solo en modo manual)
    mode: Optional[str] = None             # «auto» o «manual»
    soil_low: Optional[int] = None         # % de humedad de suelo que enciende la bomba
    soil_high: Optional[int] = None        # % que la apaga


@app.post("/api/devices/{did}/cmd")
def device_cmd(did: str, cmd: Cmd):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", did):
        raise HTTPException(400, "id de dispositivo inválido")
    payload = {k: v for k, v in cmd.model_dump().items() if v is not None}
    if not payload:
        raise HTTPException(400, "comando vacío")
    if "mode" in payload and payload["mode"] not in ("auto", "manual"):
        raise HTTPException(400, "mode debe ser auto o manual")
    for k in ("soil_low", "soil_high"):
        if k in payload and not 0 <= payload[k] <= 100:
            raise HTTPException(400, f"{k} debe estar entre 0 y 100")
    if "interval_s" in payload and not 3 <= payload["interval_s"] <= 86400:
        raise HTTPException(400, "interval_s debe estar entre 3 y 86400")
    info = mqttc.publish(f"nb/{did}/cmd", json.dumps(payload), qos=1)
    broadcast({"type": "cmd", "device": did, "cmd": payload, "ts": time.time()})
    return {"sent": payload, "mid": info.mid}


# ---------------------------------------------------------------- Núcleo
REV_LABEL = "org.opencontainers.image.revision"


def image_info(c) -> dict:
    """Imagen con la que se CREÓ el contenedor (no la que tenga hoy la etiqueta) y su revisión de código."""
    try:
        img = c.image
        rev = (img.labels or {}).get(REV_LABEL, "")
        return {"image": c.attrs.get("Config", {}).get("Image") or (img.tags or [img.short_id])[0], "rev": rev[:7]}
    except Exception:
        return {"image": c.attrs.get("Config", {}).get("Image", ""), "rev": ""}


def field_oai() -> dict:
    """Versión de OAI verificada para campo: la fija scripts/campo/imagen.sh (rev=...)."""
    try:
        txt = (Path(CHECK_SCRIPT).parent / "campo" / "imagen.sh").read_text(encoding="utf-8")
        rev = re.search(r"^rev=([0-9a-f]{40})", txt, re.M).group(1)
        return {"image": f"narrowcast-nb/oai-nbiot:campo-{rev[:7]}", "rev": rev[:7]}
    except Exception:
        return {"image": "", "rev": ""}


@app.get("/api/core")
def core():
    out = {"containers": [], "subscribers": [], "error": None}
    try:
        for c in docker.from_env().containers.list(all=True, filters={"name": "nb-"}):
            out["containers"].append({"name": c.name, "status": c.status, **image_info(c)})
        out["containers"].sort(key=lambda x: x["name"])
    except Exception as e:
        out["error"] = f"docker: {e}"
    try:
        db = MongoClient(MONGO_URI, serverSelectionTimeoutMS=1500).get_default_database()
        for s in db.subscribers.find({}, {"imsi": 1, "msisdn": 1, "slice.session.name": 1}):
            apns = [x["name"] for sl in s.get("slice", []) for x in sl.get("session", [])]
            out["subscribers"].append({"imsi": s["imsi"], "msisdn": s.get("msisdn", []), "apn": apns})
    except Exception as e:
        out["error"] = (out["error"] or "") + f" mongo: {e}"
    return out


# ----------------------------------------------------------- Suscriptores
HEX = lambda n: re.compile(rf"[0-9a-fA-F]{{{n}}}")


class SubIn(BaseModel):
    imsi: str
    k: Optional[str] = None      # Ki: obligatorio al crear; vacío al editar = no cambiar
    opc: Optional[str] = None
    amf: str = "8000"
    sqn: str = "000000000000"
    msisdn: str = ""
    apn: str = "internet"


def sub_db():
    return MongoClient(MONGO_URI, serverSelectionTimeoutMS=2000).get_default_database()


def sub_check(b: SubIn, creating: bool):
    if not re.fullmatch(r"\d{5,15}", b.imsi):
        raise HTTPException(400, "El IMSI debe tener de 5 a 15 dígitos")
    for name, val, n, req in (("K (Ki)", b.k, 32, creating), ("OPc", b.opc, 32, creating), ("AMF", b.amf, 4, True), ("SQN", b.sqn, 12, True)):
        if not val and not req:
            continue
        if not val or not HEX(n).fullmatch(val):
            raise HTTPException(400, f"{name} debe tener {n} caracteres hexadecimales")
    if b.msisdn and not re.fullmatch(r"\d{3,15}", b.msisdn):
        raise HTTPException(400, "El MSISDN debe tener de 3 a 15 dígitos")
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,63}", b.apn):
        raise HTTPException(400, "APN inválido (letras, números, punto, guion)")


# De dónde sale cada SIM que el proyecto crea por sí solo (el resto son altas manuales).
LAB_IMSI = "001010000010001"                                      # nodo de riego del Laboratorio (simlab/server.py)
TEST_IMSI = os.environ.get("SUBSCRIBER_IMSI", "001010000000001")  # SIM de prueba de .env (subscriber-provisioner)


def sub_view(s: dict) -> dict:
    """Nunca devuelve Ki ni OPc."""
    sess = [x for sl in s.get("slice", []) for x in sl.get("session", [])]
    origin = {LAB_IMSI: "lab", TEST_IMSI: "env"}.get(s["imsi"], "manual")
    return {"imsi": s["imsi"], "origin": origin, "msisdn": (s.get("msisdn") or [""])[0], "apn": [x["name"] for x in sess],
            "amf": s.get("security", {}).get("amf", ""), "created": str(s.get("createdAt", ""))[:19],
            "updated": str(s.get("updatedAt", ""))[:19]}


@app.get("/api/subscribers")
def subs_list():
    try:
        return [sub_view(s) for s in sub_db().subscribers.find({}).sort("imsi", 1)]
    except Exception as e:
        raise HTTPException(503, f"MongoDB: {e}")


# Huella que cada paso del registro deja en el log del núcleo: (contenedor, expresión, etapa). El grupo 1 es el IMSI.
ACTIVITY = (
    ("nb-mme", re.compile(r"\[(\d{15})\] (?:known|Unknown) UE by IMSI"), "mme"),
    ("nb-mme", re.compile(r"\[(\d{15})\] Attach request"), "mme"),
    ("nb-hss", re.compile(r"\[imsi-(\d{15})\] Cannot find IMSI"), "rechazo"),
    ("nb-sgwc", re.compile(r"UE IMSI\[(\d{15})\] APN"), "sesion"),
    ("nb-pgwc", re.compile(r"UE IMSI\[(\d{15})\] APN\[[^\]]*\] IPv4\[([\d.]*)\]"), "ip"),
    ("nb-mme", re.compile(r"\[(\d{15})\] Attach complete"), "listo"),
    ("nb-mme", re.compile(r"\[(\d{15})\] Detach request"), "baja"),
)


@app.get("/api/subscribers/activity")
def subs_activity(since: float = 0):
    """Uso real de cada SIM, leído del log del núcleo. since=0: lo último que quede en los logs."""
    now, events, cache = time.time(), [], {}
    try:
        cl = docker.from_env()
        for name, rx, stage in ACTIVITY:
            if name not in cache:
                try:
                    kw = {"since": int(since), "tail": 400} if since else {"tail": 3000}
                    raw = cl.containers.get(name).logs(timestamps=True, **kw).decode("utf-8", "replace")
                    cache[name] = ANSI.sub("", raw).splitlines()
                except docker.errors.NotFound:
                    cache[name] = []
            for line in cache[name]:
                m = rx.search(line)
                if not m:
                    continue
                try:  # Docker da nanosegundos; fromisoformat admite como mucho microsegundos
                    ts = datetime.fromisoformat(line[:19] + "+00:00").timestamp() + float("0." + line[20:26].rstrip("Z"))
                except ValueError:
                    continue
                if ts > since:
                    events.append({"ts": ts, "imsi": m.group(1), "stage": stage, "ip": m.group(2) if stage == "ip" else None})
    except Exception as e:
        raise HTTPException(503, f"docker: {e}")
    events.sort(key=lambda x: x["ts"])
    return {"now": now, "events": events[-200:]}


@app.post("/api/subscribers")
def subs_create(b: SubIn):
    sub_check(b, True)
    db = sub_db()
    if db.subscribers.find_one({"imsi": b.imsi}):
        raise HTTPException(409, "Ya existe un suscriptor con ese IMSI")
    amb = {"uplink": {"value": 1, "unit": 3}, "downlink": {"value": 1, "unit": 3}}
    now = datetime.now(timezone.utc)
    db.subscribers.insert_one({
        "imsi": b.imsi, "msisdn": [b.msisdn] if b.msisdn else [], "schema_version": 1,
        "subscribed_rau_tau_timer": 12, "network_access_mode": 0, "subscriber_status": 0, "access_restriction_data": 32,
        "security": {"k": b.k.upper(), "amf": b.amf.upper(), "op": None, "opc": b.opc.upper(), "sqn": b.sqn.upper()},
        "ambr": amb,
        "slice": [{"sst": 1, "default_indicator": True, "session": [{
            "name": b.apn, "type": 3,
            "qos": {"index": 9, "arp": {"priority_level": 8, "pre_emption_capability": 1, "pre_emption_vulnerability": 1}},
            "ambr": amb, "pcc_rule": []}]}],
        "createdAt": now, "updatedAt": now})
    broadcast({"type": "subs"})
    return sub_view(db.subscribers.find_one({"imsi": b.imsi}))


@app.put("/api/subscribers/{imsi}")
def subs_update(imsi: str, b: SubIn):
    b.imsi = imsi
    sub_check(b, False)
    db = sub_db()
    if not db.subscribers.find_one({"imsi": imsi}):
        raise HTTPException(404, "No existe ese suscriptor")
    sets = {"msisdn": [b.msisdn] if b.msisdn else [], "security.amf": b.amf.upper(), "slice.0.session.0.name": b.apn,
            "updatedAt": datetime.now(timezone.utc)}
    if b.k:
        sets["security.k"] = b.k.upper()
    if b.opc:
        sets["security.opc"] = b.opc.upper()
        sets["security.op"] = None
    if b.sqn:
        sets["security.sqn"] = b.sqn.upper()
    db.subscribers.update_one({"imsi": imsi}, {"$set": sets})
    broadcast({"type": "subs"})
    return sub_view(db.subscribers.find_one({"imsi": imsi}))


@app.delete("/api/subscribers/{imsi}")
def subs_delete(imsi: str):
    if not re.fullmatch(r"\d{5,15}", imsi):
        raise HTTPException(400, "IMSI inválido")
    r = sub_db().subscribers.delete_one({"imsi": imsi})
    if not r.deleted_count:
        raise HTTPException(404, "No existe ese suscriptor")
    broadcast({"type": "subs"})
    return {"deleted": imsi}


# ------------------------------------------------------------------- eNB
# Desde qué IP llega cada eNB al MME (compose.yaml): el de radio en la red de Docker o, con compose.usrp-red.yaml,
# desde el equipo (10.44.0.1); el del Laboratorio, 10.44.0.43.
ENB_IPS = {"10.44.0.40": "radio", "10.44.0.1": "radio", "10.44.0.43": "lab"}


def s1_peers(cl) -> Optional[list]:
    """Asociaciones S1 (SCTP, puerto 36412) VIVAS en el MME, leídas del kernel: no depende de cuánto haya avanzado su
    registro. Devuelve las IP remotas, o None si no se pudo leer."""
    try:
        r = cl.containers.get("nb-mme").exec_run(["cat", "/proc/net/sctp/assocs"])
        if r.exit_code != 0:
            return None
    except Exception:
        return None
    peers = []
    for line in r.output.decode("utf-8", "replace").splitlines()[1:]:
        f = line.split()
        if "<->" in f and len(f) > 11 and f[11] == "36412":
            peers += [a.lstrip("*") for a in f[f.index("<->") + 1:] if re.fullmatch(r"\*?[\d.]+", a)][:1]
    return peers


@app.get("/api/enb")
def enb_status():
    """Estado del eNB NB-IoT: contenedor, imagen frente a la verificada para campo, plan RF y asociación S1 con el MME."""
    out = {"container": None, "s1_accepted": None, "s1_lab": None, "s1_peers": [], "plan": read_plan(), "lines": [],
           "image": "", "rev": "", "expected": field_oai()}
    try:
        cl = docker.from_env()
        try:
            c = cl.containers.get(RADIO_CONTAINER)
            out["container"] = c.status
            out.update(image_info(c))
            raw = c.logs(tail=25).decode("utf-8", "replace")
            out["lines"] = ANSI.sub("", raw).splitlines()[-25:]
        except docker.errors.NotFound:
            out["container"] = "no creado"
        peers = s1_peers(cl)
        if peers is not None:
            out["s1_peers"] = peers
            out["s1_accepted"] = any(ENB_IPS.get(p) == "radio" for p in peers)
            out["s1_lab"] = any(ENB_IPS.get(p) == "lab" for p in peers)
    except Exception as e:
        out["error"] = f"docker: {e}"
    return out


ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


@app.get("/api/logs/{name}")
def logs(name: str, tail: int = 80):
    """Últimas líneas del log de un contenedor del proyecto (solo nb-*, solo lectura)."""
    if not re.fullmatch(r"nb-[a-z0-9-]{1,30}", name):
        raise HTTPException(400, "nombre de contenedor inválido")
    try:
        c = docker.from_env().containers.get(name)
        raw = c.logs(tail=max(1, min(tail, 300))).decode("utf-8", "replace")
    except docker.errors.NotFound:
        raise HTTPException(404, "el contenedor no existe")
    except Exception as e:
        raise HTTPException(500, f"docker: {e}")
    return {"name": name, "status": c.status, "lines": ANSI.sub("", raw).splitlines()}



# ------------------------------------------------------ Laboratorio (simlab)
LAB_URL = os.environ.get("LAB_URL", "http://simlab:8090")
LAB_OK = re.compile(r"^(state|events|reset|provision|scenario/(registrar|clon|intruso|baja)|node/(env|ping|firmware)|oai/log|radio/(config|apply))$")
OAI_SCENARIOS = {"scenario/registrar", "scenario/clon", "scenario/intruso", "radio/apply"}     # cada uno necesita un arranque nuevo de OAI


def lab_bridge():
    """Reenvía al navegador (SSE) los eventos del simulador. Reintenta si el simulador no está."""
    while True:
        try:
            with urllib.request.urlopen(LAB_URL + "/stream", timeout=40) as r:
                broadcast({"type": "lab_link", "up": True})
                for line in r:
                    if line.startswith(b"data: "):
                        broadcast({"type": "lab", "ev": json.loads(line[6:])})
        except Exception:
            pass
        try:
            broadcast({"type": "lab_link", "up": False})
        except Exception:
            pass
        time.sleep(3)


OAI_LAB_CONTAINER = "nb-oai-lab"


def oai_watchdog():
    """Si OAI se cae solo (SIGSEGV, código 139) mientras el simulador ejecuta un escenario, lo vuelve a arrancar."""
    while True:
        time.sleep(4)
        try:
            c = docker.from_env().containers.get(OAI_LAB_CONTAINER)
            if c.status == "exited" and c.attrs["State"].get("ExitCode") not in (0, 137, 143):
                with urllib.request.urlopen(LAB_URL + "/state", timeout=4) as r:
                    if json.loads(r.read()).get("job"):
                        c.start()
        except Exception:
            pass


@app.post("/api/oai-lab/{action}")
def oai_lab(action: str):
    if FIELD_SOCKET and action == "start" and field_request("status")["job"]:
        raise HTTPException(409, "Hay una operación de campo en curso.")
    """Enciende o apaga el eNB de OAI con radio falsa del Laboratorio (no emite RF; no es el eNB real del perfil «radio»)."""
    if action not in ("start", "stop"):
        raise HTTPException(404, "acción desconocida")
    try:
        c = docker.from_env().containers.get(OAI_LAB_CONTAINER)
    except docker.errors.NotFound:
        raise HTTPException(404, f"El contenedor {OAI_LAB_CONTAINER} no existe: docker compose --profile oailab create oai-lab")
    except Exception as e:
        raise HTTPException(500, f"docker: {e}")
    if action == "stop":
        c.stop(timeout=10)
    elif c.status == "running":
        c.restart(timeout=10)       # reinicio: OAI solo conecta un UE simulado por arranque
    else:
        c.start()
    return {"ok": True, "action": action}


@app.get("/api/lab/upstats")
def lab_upstats():
    """Contadores del plano de usuario en el núcleo: interfaz ogstun del PGW-U (UPF). Subida = lo que escribe el UE en el túnel (rx de la interfaz)."""
    try:
        c = docker.from_env().containers.get("nb-pgwu")
        r = c.exec_run(["sh", "-c", "cd /sys/class/net/ogstun/statistics && cat rx_packets rx_bytes tx_packets tx_bytes"])
        v = [int(x) for x in r.output.decode().split()]
        return {"t": time.time(), "up_pkts": v[0], "up_bytes": v[1], "down_pkts": v[2], "down_bytes": v[3]}
    except Exception as e:
        raise HTTPException(500, f"docker: {e}")


@app.get("/api/lab/corelog")
def lab_corelog(since: float, until: float = 0, imsi: str = ""):
    """Lo que registró el núcleo (MME, HSS, SGW-C, PGW-C, PCRF) en una ventana de tiempo, para contrastarlo con el simulador."""
    if imsi and not re.fullmatch(r"\d{5,15}", imsi):
        raise HTTPException(400, "IMSI inválido")
    out = []
    try:
        cl = docker.from_env()
        for name, short in (("nb-mme", "MME"), ("nb-hss", "HSS"), ("nb-sgwc", "SGW-C"), ("nb-pgwc", "PGW-C"), ("nb-pcrf", "PCRF")):
            try:
                c = cl.containers.get(name)
                raw = c.logs(since=int(since) - 1, until=int(until) + 2 if until else None, timestamps=True).decode("utf-8", "replace")
            except Exception:
                continue
            for ln in ANSI.sub("", raw).splitlines():
                ts, _, txt = ln.partition(" ")
                if "epoll" in txt or not txt.strip():
                    continue
                if imsi and imsi not in txt:
                    continue
                out.append({"ts": ts, "c": short, "text": txt.strip()[:260]})
    except Exception as e:
        raise HTTPException(500, f"docker: {e}")
    out.sort(key=lambda x: x["ts"])
    return {"lines": out[-250:]}


# ------------------------------------------------- Laboratorio: testigo de red (captura del puente Docker)
LABCAP_DIR = DATA_DIR / "labcap"
CAP_CONTAINER, CAP_NET, CAP_KEEP, CAP_MAX_BYTES = "nb-labcap", "narrowcast-nb-core", 5, 200 * 1024 * 1024
cap = {"file": None, "reader": None, "since": None, "error": "", "seq": 0}
cap_buf: deque = deque(maxlen=5000)
cap_lock = threading.Lock()


def _host_path(cl, inside: Path) -> str:
    """Ruta en el equipo de un directorio montado en este contenedor (docker run necesita la del equipo)."""
    me = cl.containers.get(os.environ.get("HOSTNAME", "nb-app"))
    for m in me.attrs.get("Mounts", []):
        if str(inside).startswith(m["Destination"]):
            return m["Source"] + str(inside)[len(m["Destination"]):]
    raise RuntimeError(f"{inside} no está montado desde el equipo")


def capture_running() -> bool:
    try:
        return docker.from_env().containers.get(CAP_CONTAINER).status == "running"
    except Exception:
        return False


def capture_start(force_new: bool = False):
    """Arranca tcpdump sobre el puente de la red del proyecto (en un contenedor con la imagen del núcleo, que ya lo trae).
    Escribe data/labcap/cap-<fecha>.pcap; el panel lo lee mientras crece."""
    with cap_lock:
        cl = docker.from_env()
        try:
            c = cl.containers.get(CAP_CONTAINER)
            if c.status == "running" and cap["file"] and not force_new:
                return
            c.remove(force=True)
        except docker.errors.NotFound:
            pass
        try:
            net = cl.networks.get(CAP_NET)
            br = (net.attrs.get("Options") or {}).get("com.docker.network.bridge.name") or "br-" + net.id[:12]
            image = cl.containers.get("nb-mme").attrs["Config"]["Image"]
            LABCAP_DIR.mkdir(parents=True, exist_ok=True)
            name = time.strftime("cap-%Y%m%d-%H%M%S.pcap", time.gmtime())
            cl.containers.run(image, entrypoint="tcpdump", command=["-i", br, "-U", "-s", "0", "-w", f"/out/{name}", labcap.BPF],
                              name=CAP_CONTAINER, network_mode="host", cap_add=["NET_RAW", "NET_ADMIN"], detach=True, auto_remove=True,
                              volumes={_host_path(cl, LABCAP_DIR): {"bind": "/out", "mode": "rw"}})
            cap.update(file=LABCAP_DIR / name, reader=labcap.PcapReader(LABCAP_DIR / name), since=time.time(), error="")
            for old in sorted(LABCAP_DIR.glob("cap-*.pcap"))[:-CAP_KEEP]:     # solo las capturas propias del panel
                old.unlink(missing_ok=True)
        except Exception as e:
            cap["error"] = f"no se pudo iniciar la captura: {e}"
            raise


def capture_loop():
    """Lee lo nuevo de la captura, lo decodifica y lo reenvía al navegador como eventos «cap»."""
    while True:
        time.sleep(0.4)
        r = cap["reader"]
        if not r:
            continue
        try:
            for t, data, n in r.read():
                for rec in labcap.decode(t, data, n):
                    cap["seq"] += 1
                    rec["seq"] = cap["seq"]
                    cap_buf.append(rec)
                    broadcast({"type": "cap", "p": rec})
            if cap["file"] and cap["file"].exists() and cap["file"].stat().st_size > CAP_MAX_BYTES:
                capture_start(force_new=True)
        except Exception as e:
            cap["error"] = f"lectura de la captura: {e}"


def capture_status() -> dict:
    return {"running": capture_running(), "file": cap["file"].name if cap["file"] else None, "since": cap["since"],
            "error": cap["error"], "lanes": labcap.LANES}


@app.post("/api/lab/capture/start")
def lab_capture_start():
    try:
        capture_start()
    except Exception as e:
        raise HTTPException(500, str(e))
    return capture_status()


@app.post("/api/lab/capture/stop")
def lab_capture_stop():
    try:
        docker.from_env().containers.get(CAP_CONTAINER).stop(timeout=3)
    except Exception:
        pass
    return capture_status()


@app.get("/api/lab/capture")
def lab_capture(since: int = 0):
    return {**capture_status(), "packets": [p for p in list(cap_buf) if p["seq"] > since][-2000:]}


@app.get("/api/lab/capture/pcap")
def lab_capture_pcap():
    """La captura en curso, para abrirla en Wireshark."""
    f = cap["file"]
    if not f or not f.exists():
        raise HTTPException(404, "no hay captura")
    return FileResponse(f, media_type="application/vnd.tcpdump.pcap", filename=f.name)


@app.api_route("/api/lab/{path:path}", methods=["GET", "POST", "DELETE"])
def lab_proxy(path: str, request: Request):
    """El navegador solo habla con el panel; el panel reenvía al simulador (rutas permitidas)."""
    if not LAB_OK.match(path):
        raise HTTPException(404, "ruta del laboratorio no permitida")
    if path.startswith(("scenario/", "radio/apply")):      # una sola operación a la vez: se comprueba ANTES de tocar OAI (un doble clic no debe reiniciarlo dos veces)
        try:
            with urllib.request.urlopen(LAB_URL + "/state", timeout=5) as r:
                job = json.loads(r.read()).get("job")
            if job:
                raise HTTPException(409, f"Ya hay una operación en curso: {job}. Espera a que termine.")
        except HTTPException:
            raise
        except Exception:
            pass
    if path.startswith("scenario/"):
        try:
            capture_start()           # el testigo de red tiene que estar escuchando antes de que pase nada
        except Exception:
            pass                      # sin captura el escenario funciona igual; el panel lo indica
    if path in OAI_SCENARIOS:
        oai_lab("start")          # OAI solo conecta un UE por arranque: se reinicia antes de cada registro
    url = f"{LAB_URL}/{path}" + (f"?{request.url.query}" if request.url.query else "")
    req = urllib.request.Request(url, method=request.method, data=b"" if request.method != "GET" else None)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read() or b"{}"
            if path == "node/firmware":
                return PlainTextResponse(raw.decode())
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read()).get("detail", e.reason)
        except Exception:
            detail = e.reason
        raise HTTPException(e.code, detail)
    except Exception:
        raise HTTPException(503, "El simulador (nb-simlab) no responde. ¿Está levantado? docker compose up -d simlab")


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
