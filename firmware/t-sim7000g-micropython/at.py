# Puente minimo ESP32 -> SIM7000G (LilyGO T-SIM7000G): UART1 TX=27 RX=26, PWRKEY=4. Pines de la LilyGO T-SIM7000G, verificados el 2026-12-10 (el módem responde a AT tras el pulso en GPIO 4).
from machine import UART, Pin
import time
u = UART(1, baudrate=115200, tx=27, rx=26, timeout=50)
pwr = Pin(4, Pin.OUT)

def at(cmd, wait_ms=1500):
    while u.any(): u.read()
    u.write(cmd + "\r\n")
    t = time.ticks_ms(); out = b""
    while time.ticks_diff(time.ticks_ms(), t) < wait_ms:
        if u.any(): out += u.read()
        time.sleep_ms(20)
    return out.decode("utf-8", "replace").strip()

def pulse(level_first=1, ms=1000):
    # pulso en PWRKEY (en la placa hay un transistor que invierte el nivel)
    pwr.value(level_first); time.sleep_ms(ms); pwr.value(1 - level_first)

def alive():
    for _ in range(3):
        r = at("AT", 500)
        if "OK" in r: return True
    return False
