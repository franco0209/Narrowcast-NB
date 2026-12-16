"""Se ejecuta en el espacio de red del PGW-U. Solo confirma el reto de esta sesión."""
import re
import socket
import sys
import time

token = sys.stdin.buffer.readline(32).strip()
if not re.fullmatch(b"NB1-[0-9a-f]{16}", token):
    sys.exit(2)
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind(("10.58.0.1", 7777))
    print("READY", flush=True)
    deadline = time.monotonic() + 460
    while time.monotonic() < deadline:
        sock.settimeout(max(.1, deadline-time.monotonic()))
        try:
            payload, (ip, _) = sock.recvfrom(128)
        except socket.timeout:
            break
        if payload == token and ip.startswith("10.58.") and ip != "10.58.0.1":
            print("RECEIVED", ip, flush=True)
            sys.exit(0)
sys.exit(1)
