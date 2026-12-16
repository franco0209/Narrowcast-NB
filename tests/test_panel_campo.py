"""Pruebas del servicio local de campo sin utilizar el USRP, módem o Docker."""
import importlib.util
import os
import subprocess
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("panel", ROOT/"scripts/campo/panel.py")
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)
FORM = dict(who="Laboratorio", mode="cable", attenuation=60, authorized=True, confirm="EMITIR")


@pytest.mark.parametrize("patch", [
    {"authorized": False}, {"who": "A\nportadora_libre: si"}, {"mode":"auto"},
    {"attenuation":59}, {"attenuation":"60"}, {"who":""},
])
def test_permission(patch):
    with pytest.raises(ValueError):
        panel.plan(FORM | patch)


def test_radio_profile(tmp_path):
    path = tmp_path/"plan"
    for mode in ("cable", "antena"):
        path.write_text(panel.plan(FORM | {"mode":mode}))
        env = dict(os.environ, RF_PLAN=str(path), CAMPO_FIX21="1")
        subprocess.run([ROOT/"scripts/rf-check.sh"], env=env, check=True)
        subprocess.run([ROOT/"scripts/oai-enb-start.sh","--validar-plan"], env=env, check=True)


def test_interlocks(monkeypatch, tmp_path):
    c = panel.Controller()
    info = dict(hostOK=True, coreOK=True, usb=True, ram=2048, tx=False, lab=False)
    monkeypatch.setattr(panel, "inventory", lambda: info)
    monkeypatch.setattr(panel, "PLAN", tmp_path/"plan")
    monkeypatch.setattr(panel.sp, "Popen", lambda *a, **kw: pytest.fail("inicio inesperado"))
    for action in ("session", "shell", "stop"):
        with pytest.raises(ValueError):
            c.start(action, FORM)
    c.scan = time.monotonic()+60
    with pytest.raises(ValueError):
        c.start("session", FORM)
    c.modem = c.host = True
    with pytest.raises(ValueError):
        c.start("session", FORM | {"confirm":""})
    info["lab"] = True
    with pytest.raises(ValueError):
        c.start("session", FORM)
    assert not panel.PLAN.exists()


def test_private_console():
    c = panel.Controller()
    c.line(">> AT+CIMI | 123456789012345")
    c.line("PASS 123456789012345")
    c.line("eNB | Msg3 en MAC")
    c.line("Módem | CEREG 1")
    assert "12345" not in str(c.log)
    assert c.metrics == {"Msg3 en MAC", "CEREG"}


def test_flow_without_hardware(monkeypatch, tmp_path):
    import sys
    from threading import Event

    c = panel.Controller()
    monkeypatch.setattr(panel, "inventory", lambda: dict(
        hostOK=True, coreOK=True, usb=True, ram=2048, tx=False, lab=False))
    monkeypatch.setattr(panel, "PLAN", tmp_path/"plan")
    stopped = Event()
    monkeypatch.setattr(c, "shutdown", stopped.set)
    outputs = {"host": "CPU 12 fair_server runtime 0", "core": "",
               "modem": '+CFUN: 0\n+CMNB: 2\n+CBANDCFG: "NB-IOT",8',
               "scan": "DL UL -> LIBRE", "session": "eNB | Msg3 en MAC\nMódem | CEREG 1"}
    monkeypatch.setattr(panel, "COMMANDS", {
        name: [sys.executable, "-c", f"print({out!r})"] for name, out in outputs.items()})
    for name in outputs:
        c.start(name, FORM)
        until = time.monotonic()+5
        while c.job and time.monotonic() < until:
            time.sleep(.01)
        assert not c.job and not c.error
    assert stopped.is_set() and c.scan == 0
    assert c.metrics == {"Msg3 en MAC", "CEREG"}


def test_udp_requires_cp2(monkeypatch, tmp_path):
    c = panel.Controller()
    c.host = c.modem = True
    c.scan = time.monotonic()+120
    monkeypatch.setattr(panel, "PLAN", tmp_path/"plan")
    monkeypatch.setattr(panel, "inventory", lambda: dict(
        hostOK=True, coreOK=True, usb=True, ram=2048, tx=False, lab=False, cp2=False))
    with pytest.raises(ValueError, match="CP2"):
        c.start("session", FORM | {"udp":True})
    assert not panel.PLAN.exists()


def test_sim7000_udp_prompt():
    import runpy
    import types
    code = ROOT/"scripts/campo/udp-sim7000.py"
    token = "NB1-0123456789abcdef"
    writes = []
    responses = [b"+CASEND: 0,20\r\n", b"OK\r\n+CASEND: 0,0,20\r\n"]
    uart = types.SimpleNamespace(any=lambda: bool(responses), read=lambda: responses.pop(0), write=writes.append)
    clock = types.SimpleNamespace(ticks_ms=lambda: 0, ticks_diff=lambda a,b: a-b, sleep_ms=lambda _:None)
    def send(cmd, timeout):
        if cmd=="AT+CNACT?":
            return "+CNACT: 1,10.58.0.9", 0
        return ("+CAOPEN: 0,0" if cmd.startswith("AT+CAOPEN=") else "OK"), 0
    probe = runpy.run_path(str(code), init_globals=dict(time=clock, at=types.SimpleNamespace(u=uart),
                           send_wait=send, margen=90, t0=0))["udp_probe"]
    probe(token)
    assert writes == ["AT+CASEND=0,20\r\n", token.encode()]
