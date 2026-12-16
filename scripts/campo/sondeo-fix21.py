# MicroPython del SIM7000G. sesion.sh inyecta el margen en segundos.
import at, time
t0 = time.ticks_ms()
def ts():
    return "{:.1f}".format(time.ticks_diff(time.ticks_ms(), t0) / 1000.0)
def drain_urc():
    buf = b""
    while at.u.any():
        d = at.u.read()
        if d: buf += d
        time.sleep_ms(10)
    if buf:
        txt = buf.decode("utf-8", "replace").replace("\r", " ").replace("\n", " ").strip()
        if txt: print("[t=" + ts() + "s URC]", txt)
def send_wait(cmd, max_ms=5000):
    drain_urc()
    st = time.ticks_ms()
    at.u.write(cmd + "\r\n")
    buf = b""
    done = False
    while time.ticks_diff(time.ticks_ms(), st) < max_ms:
        if at.u.any():
            d = at.u.read()
            if d:
                buf += d
                s = buf.decode("utf-8", "replace")
                lines = [ln.strip() for ln in s.replace("\r", "\n").split("\n") if ln.strip()]
                if any(ln == "OK" or ln == "ERROR" or ln.startswith("+CME ERROR") or ln.startswith("+CMS ERROR") for ln in lines):
                    done = True
                    break
        time.sleep_ms(25)
    if not done:
        at.u.write("\r\n")
        time.sleep_ms(500)
        while at.u.any():
            d = at.u.read()
            if d: buf += d
            time.sleep_ms(20)
    dt = time.ticks_diff(time.ticks_ms(), st) / 1000.0
    out = buf.decode("utf-8", "replace").replace("\r", " ").replace("\n", " ").strip()
    return out, dt

print("CFUN1:", send_wait("AT+CFUN=1", 10000))
time.sleep(3)
for sc in ("AT+CMEE=2", "AT+CPIN?", "AT+NBSC?", "AT+CNBS?", "AT+NCELLLOCK?", "AT+CEREG=2", "AT+COPS=0"):
    r, dt = send_wait(sc, 5000)
    print("INIT", sc, "({:.2f}s) ->".format(dt), r)

registered = False
while time.ticks_diff(time.ticks_ms(), t0) < margen * 1000:
    drain_urc()
    s = time.ticks_diff(time.ticks_ms(), t0) // 1000
    parts = []
    for c in ("AT+CEREG?", "AT+CPSI?", "AT+CSQ", "AT+CENG?", "AT+CEER"):
        r, _ = send_wait(c, 3000)
        parts.append(r)
    line = " | ".join(parts)
    print(s, line)
    if "+CEREG: 2,1" in line or "+CEREG: 2,5" in line:
        if not registered:
            registered = True
            for qc in ("AT+CGPADDR", "AT+COPS?", "AT+CNSMOD?"):
                r, dt = send_wait(qc, 4000)
                print("REG", qc, "({:.2f}s) ->".format(dt), r)
            if token:
                try:
                    udp_probe(token)
                except Exception as exc:
                    print("UDP error", type(exc).__name__)
    for _ in range(10):
        drain_urc()
        time.sleep_ms(200)
