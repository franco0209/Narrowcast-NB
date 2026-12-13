"""Testigo de red del Laboratorio: decodifica la captura del puente Docker del proyecto (narrowcast-nb-core).

Cada componente tiene su IP fija (compose.yaml), así que cada paquete dice por qué enlace 3GPP pasó. Se reconocen sin
librerías externas: S1AP (procedimiento y NAS dentro), NAS EMM/ESM (nombre, IMSI, temporizadores PSM/eDRX), Diameter
(S6a, Gx), GTPv2-C (S11, S5-C), PFCP (Sxa, Sxb), GTP-U (S1-U, S5-U) con su contenido IP, MQTT (SGi y aplicación) y la
radio simulada del Laboratorio (UDP 9100-9102 entre el nodo y OAI).

Lo que NO se ve en la red: la señalización de bajada que llega al nodo simulado (OAI la deja en su registro y el
simulador la lee de ahí) y todo lo interno de cada contenedor.
"""
import struct

LANES = ["ue", "enb", "mme", "hss", "sgwc", "sgwu", "pgwc", "pgwu", "pcrf", "mosq", "panel"]
IP_LANE = {"10.44.0.42": "ue", "10.44.0.43": "enb", "10.44.0.40": "enb", "10.44.0.10": "mme", "10.44.0.11": "hss",
           "10.44.0.12": "sgwc", "10.44.0.13": "sgwu", "10.44.0.14": "pgwc", "10.44.0.15": "pgwu", "10.44.0.16": "pcrf",
           "10.44.0.5": "mosq", "10.44.0.6": "panel"}
IFACE = {("enb", "ue"): "Uu (simulada)", ("enb", "mme"): "S1-MME", ("hss", "mme"): "S6a", ("mme", "sgwc"): "S11",
         ("pgwc", "sgwc"): "S5-C", ("pcrf", "pgwc"): "Gx", ("sgwc", "sgwu"): "Sxa", ("pgwc", "pgwu"): "Sxb",
         ("enb", "sgwu"): "S1-U", ("pgwu", "sgwu"): "S5-U", ("mosq", "pgwu"): "SGi", ("mosq", "panel"): "MQTT (app)"}
# Filtro de tcpdump: solo lo que viaja por interfaces de la red móvil (sin MongoDB, HTTP del panel, DNS...)
BPF = ("sctp or udp port 2123 or udp port 2152 or udp port 8805 or port 3868 or tcp port 1883 "
       "or udp portrange 9100-9102")

# ------------------------------------------------------------------------------------------- NAS (TS 24.301)
EMM = {0x41: "Attach request", 0x42: "Attach accept", 0x43: "Attach complete", 0x44: "Attach reject", 0x45: "Detach request",
       0x46: "Detach accept", 0x48: "Tracking area update request", 0x49: "Tracking area update accept",
       0x4A: "Tracking area update complete", 0x4B: "Tracking area update reject", 0x4C: "Extended service request",
       0x4E: "Service reject", 0x50: "GUTI reallocation command", 0x51: "GUTI reallocation complete",
       0x52: "Authentication request", 0x53: "Authentication response", 0x54: "Authentication reject",
       0x55: "Identity request", 0x56: "Identity response", 0x5C: "Authentication failure", 0x5D: "Security mode command",
       0x5E: "Security mode complete", 0x5F: "Security mode reject", 0x60: "EMM status", 0x61: "EMM information",
       0x62: "Downlink NAS transport", 0x63: "Uplink NAS transport"}
ESM = {0xC1: "Activate default EPS bearer context request", 0xC2: "Activate default EPS bearer context accept",
       0xD0: "PDN connectivity request", 0xD1: "PDN connectivity reject", 0xE8: "ESM status", 0xD9: "ESM information request"}
EMM_CAUSE = {2: "IMSI desconocido en el HSS", 3: "UE ilegal", 6: "ME ilegal", 7: "servicios EPS no permitidos",
             11: "PLMN no permitida", 12: "área no permitida", 15: "sin celdas adecuadas", 19: "fallo ESM", 20: "MAC failure",
             21: "Synch failure", 22: "congestión"}


def _timer(v: int, kind: str) -> str:
    """GPRS timer (T3412, T3324) y GPRS timer 3 (T3412 extendido), TS 24.008 §10.5.7.3/10.5.7.4a."""
    unit, n = v >> 5, v & 0x1F
    units = ({0: (2, "s"), 1: (1, "min"), 2: (6, "min")} if kind == "t" else
             {0: (10, "min"), 1: (1, "h"), 2: (10, "h"), 3: (2, "s"), 4: (30, "s"), 5: (1, "min"), 6: (320, "h")})
    if unit not in units:
        return "desactivado"
    k, u = units[unit]
    return f"{n * k} {u}"


def _digits(b: bytes) -> str:
    out = ""
    for x in b:
        for d in (x & 0x0F, x >> 4):
            if d < 10:
                out += str(d)
    return out


def _opt_ies(e: bytes, p: int, out: dict):
    """IE opcionales TLV/TV de un mensaje EMM (los que importan para PSM/eDRX y la red)."""
    while p < len(e):
        iei = e[p]
        if iei >= 0x80:                            # tipo 1 y 2: un solo octeto
            p += 1
            continue
        if iei >= 0x70 and iei <= 0x7F:            # TLV-E (Rel-13: ePCO 0x7B, contenedor ESM 0x78)
            if p + 3 > len(e):
                break
            n = int.from_bytes(e[p + 1:p + 3], "big")
            p += 3 + n
            continue
        if p + 2 > len(e):
            break
        n = e[p + 1]
        v = e[p + 2:p + 2 + n]
        if iei == 0x5E and v:
            out["T3412 extendido"] = _timer(v[0], "t3")
        elif iei == 0x6A and v:
            out["T3324 (PSM)"] = _timer(v[0], "t")
        elif iei == 0x6E and v:
            out["eDRX"] = f"ciclo 0x{v[0] & 0x0F:X}, ventana 0x{v[0] >> 4:X}"
        elif iei == 0x64 and v:
            out["EPS network feature support"] = v.hex()
        elif iei == 0x17 and v:
            out["T3402"] = _timer(v[0], "t")
        elif iei == 0x50:
            out["GUTI"] = "asignado"
        p += 2 + n


def nas(b: bytes) -> dict:
    """Nombre y campos de un NAS EPS. Con EEA0 (el Laboratorio no cifra) el contenido se lee aunque vaya protegido."""
    if len(b) < 2:
        return {}
    pd, sec = b[0] & 0x0F, b[0] >> 4
    out = {}
    if pd == 7 and sec in (1, 2, 3, 4):
        out["protegido"] = {1: "integridad", 2: "integridad y cifrado", 3: "integridad (contexto nuevo)", 4: "integridad y cifrado (contexto nuevo)"}[sec]
        b = b[6:]
        if len(b) < 2:
            return out
        pd = b[0] & 0x0F
    if pd == 2 and len(b) >= 3:
        out["nas"] = ESM.get(b[2], f"ESM 0x{b[2]:02X}")
        return out
    if pd != 7:
        return out
    t = b[1]
    out["nas"] = EMM.get(t, f"EMM 0x{t:02X}")
    try:
        if t == 0x41:                                   # Attach request: tipo, identidad, capacidades, ESM, opcionales
            n = b[3]
            ident = b[4:4 + n]
            if ident and ident[0] & 0x07 == 1:
                out["IMSI"] = _imsi(ident)
            p = 4 + n
            p += 1 + b[p]                               # UE network capability (LV)
            p += 2 + int.from_bytes(b[p:p + 2], "big")  # contenedor ESM (LV-E)
            _opt_ies(b, p, out)
            out["pide PSM"] = "sí" if "T3324 (PSM)" in out else "no"
            out["pide eDRX"] = "sí" if "eDRX" in out else "no"
        elif t == 0x42:                                 # Attach accept
            out["T3412"] = _timer(b[3], "t")
            p = 4
            p += 1 + b[p]                               # lista de TAI (LV)
            p += 2 + int.from_bytes(b[p:p + 2], "big")  # contenedor ESM (LV-E)
            _opt_ies(b, p, out)
        elif t in (0x44, 0x5C, 0x4B, 0x4E) and len(b) > 2:
            out["causa"] = EMM_CAUSE.get(b[2], str(b[2]))
    except (IndexError, ValueError):
        pass
    return out


def _imsi(ident: bytes) -> str:
    d = [ident[0] >> 4]
    for x in ident[1:]:
        d += [x & 0x0F, x >> 4]
    return "".join(str(x) for x in d if x < 10)


# ------------------------------------------------------------------------------------------- S1AP (TS 36.413)
S1AP_PROC = {0: "Handover Preparation", 5: "E-RAB Setup", 6: "E-RAB Modify", 7: "E-RAB Release", 9: "Initial Context Setup",
             10: "Paging", 11: "Downlink NAS Transport", 12: "Initial UE Message", 13: "Uplink NAS Transport", 14: "Reset",
             15: "Error Indication", 16: "NAS Non Delivery Indication", 17: "S1 Setup", 18: "UE Context Release Request",
             21: "UE Context Modification", 22: "UE Capability Info Indication", 23: "UE Context Release",
             29: "eNB Configuration Update", 30: "MME Configuration Update"}
REQ_RESP = {9, 14, 17, 21, 23, 29, 30, 5, 6, 7, 0}    # procedimientos de clase 1: petición y respuesta


def _lenet(b: bytes, p: int):
    """Determinante de longitud APER (sin restricción): (longitud, posición del contenido)."""
    if b[p] < 0x80:
        return b[p], p + 1
    return ((b[p] & 0x3F) << 8) | b[p + 1], p + 2


def s1ap(b: bytes) -> dict:
    kind, proc = b[0] >> 5, b[1]
    name = S1AP_PROC.get(proc, f"S1AP proc {proc}")
    if proc == 23:                                      # lo inicia el MME: Command / Complete
        name += {0: " Command", 1: " Complete"}.get(kind, "")
    elif proc in REQ_RESP:
        name += {0: " Request", 1: " Response", 2: " Failure"}.get(kind, "")
    out = {"name": name}
    try:                                                # IE NAS-PDU (id 26) dentro del contenedor de IE
        _, p = _lenet(b, 3)
        p += 1
        count = int.from_bytes(b[p:p + 2], "big")
        p += 2
        for _ in range(count):
            ie = int.from_bytes(b[p:p + 2], "big")
            n, q = _lenet(b, p + 3)
            if ie == 26:
                m, r = _lenet(b, q)
                out.update(nas(b[r:r + m]))
            elif ie == 24 and kind == 0 and proc == 9:  # E-RAB a crear: hay al menos un portador
                out["E-RAB"] = "a crear"
            p = q + n
    except (IndexError, ValueError):
        pass
    if "nas" in out:
        out["name"] = f"{name} · {out['nas']}"
    return out


# ------------------------------------------------------------------------------------------- Diameter (RFC 6733, TS 29.272/29.212)
DIAM = {257: ("CER", "CEA", "Capabilities-Exchange"), 280: ("DWR", "DWA", "Device-Watchdog"), 282: ("DPR", "DPA", "Disconnect-Peer"),
        316: ("ULR", "ULA", "Update-Location"), 317: ("CLR", "CLA", "Cancel-Location"), 318: ("AIR", "AIA", "Authentication-Information"),
        321: ("PUR", "PUA", "Purge-UE"), 323: ("NOR", "NOA", "Notify"), 272: ("CCR", "CCA", "Credit-Control"), 258: ("RAR", "RAA", "Re-Auth")}
KEEP_DIAM = {257, 280}


def _avps(b: bytes, p: int, end: int, out: dict):
    while p + 8 <= end:
        code, flags, n = struct.unpack("!IB", b[p:p + 5]) + (int.from_bytes(b[p + 5:p + 8], "big"),)
        h = 12 if flags & 0x80 else 8
        v = b[p + h:p + n]
        if code == 1:
            out["IMSI"] = v.decode(errors="replace")
        elif code == 268 and len(v) == 4:
            out["resultado"] = int.from_bytes(v, "big")
        elif code == 297:                               # Experimental-Result (agrupado)
            _avps(b, p + h, p + n, out)
        elif code == 298 and len(v) == 4:
            out["resultado"] = int.from_bytes(v, "big")
        elif code == 1032 and len(v) == 4:              # RAT-Type (TS 29.212): 1004 = EUTRAN-NB-IoT
            out["RAT"] = {1004: "EUTRAN", 1005: "EUTRAN-NB-IoT"}.get(int.from_bytes(v, "big"), str(int.from_bytes(v, "big")))
        if n < 8:
            break
        p += (n + 3) & ~3


def diameter(b: bytes):
    """Puede haber varios mensajes en un segmento: devuelve una lista."""
    msgs, p = [], 0
    while p + 20 <= len(b) and b[p] == 1:
        n = int.from_bytes(b[p + 1:p + 4], "big")
        flags, code = b[p + 4], int.from_bytes(b[p + 5:p + 8], "big")
        req = bool(flags & 0x80)
        short = DIAM.get(code, (f"Diameter {code} req", f"Diameter {code} ans", ""))
        out = {"name": f"{short[0 if req else 1]} ({short[2]})" if short[2] else short[0 if req else 1], "keep": code in KEEP_DIAM}
        _avps(b, p + 20, p + n, out)
        if "resultado" in out:
            r = out["resultado"]
            out["resultado"] = {2001: "2001 éxito", 5001: "5001 usuario desconocido", 5420: "5420 sin suscripción EPS",
                                4181: "4181 sin datos de autenticación"}.get(r, str(r))
            if r >= 3000:
                out["bad"] = True
        msgs.append(out)
        if n < 20:
            break
        p += n
    return msgs


# ------------------------------------------------------------------------------------------- GTPv2-C, PFCP, GTP-U
GTPV2 = {1: "Echo Request", 2: "Echo Response", 32: "Create Session Request", 33: "Create Session Response",
         34: "Modify Bearer Request", 35: "Modify Bearer Response", 36: "Delete Session Request", 37: "Delete Session Response",
         95: "Create Bearer Request", 96: "Create Bearer Response", 170: "Release Access Bearers Request",
         171: "Release Access Bearers Response", 176: "Downlink Data Notification", 177: "Downlink Data Notification Ack"}
PFCP = {1: "Heartbeat Request", 2: "Heartbeat Response", 5: "Association Setup Request", 6: "Association Setup Response",
        50: "Session Establishment Request", 51: "Session Establishment Response", 52: "Session Modification Request",
        53: "Session Modification Response", 54: "Session Deletion Request", 55: "Session Deletion Response",
        56: "Session Report Request", 57: "Session Report Response"}


def gtpv2(b: bytes) -> dict:
    t = b[1]
    out = {"name": GTPV2.get(t, f"GTPv2 {t}"), "keep": t in (1, 2)}
    p = 12 if b[0] & 0x08 else 8
    try:
        while p + 4 <= len(b):
            it, n = b[p], int.from_bytes(b[p + 1:p + 3], "big")
            v = b[p + 4:p + 4 + n]
            if it == 1:
                out["IMSI"] = _digits(v)
            elif it == 2 and v:
                out["causa"] = "aceptada" if v[0] == 16 else str(v[0])
                if v[0] not in (16, 17, 18, 19):
                    out["bad"] = True
            elif it == 82 and v:                        # RAT Type (TS 29.274): 8 = NB-IoT
                out["RAT"] = {6: "EUTRAN", 8: "EUTRAN-NB-IoT"}.get(v[0], str(v[0]))
            p += 4 + n
    except IndexError:
        pass
    return out


def pfcp(b: bytes) -> dict:
    return {"name": PFCP.get(b[1], f"PFCP {b[1]}"), "keep": b[1] in (1, 2)}


MQTT = {1: "CONNECT", 2: "CONNACK", 3: "PUBLISH", 4: "PUBACK", 8: "SUBSCRIBE", 9: "SUBACK", 12: "PINGREQ", 13: "PINGRESP", 14: "DISCONNECT"}


def ip_inner(b: bytes) -> dict:
    """Paquete IP del usuario (dentro de GTP-U o de la radio simulada)."""
    if len(b) < 20 or b[0] >> 4 != 4:
        return {"name": "IP"}
    ihl, proto = (b[0] & 0x0F) * 4, b[9]
    src, dst = ".".join(map(str, b[12:16])), ".".join(map(str, b[16:20]))
    out = {"ip": f"{src} → {dst}"}
    l4 = b[ihl:]
    if proto == 1 and l4:
        out["name"] = {8: "ICMP echo request (ping)", 0: "ICMP echo reply"}.get(l4[0], f"ICMP {l4[0]}")
    elif proto == 6 and len(l4) >= 20:
        sp, dp = struct.unpack("!HH", l4[:4])
        payload = l4[(l4[12] >> 4) * 4:]
        if 1883 in (sp, dp) and payload:
            out.update(mqtt(payload))
        else:
            fl = l4[13]
            tags = [n for bit, n in ((0x02, "SYN"), (0x01, "FIN"), (0x04, "RST")) if fl & bit]
            out["name"] = f"TCP {'/'.join(tags) or 'ACK'} {sp}→{dp}"
            out["keep"] = not tags and not payload
    elif proto == 17:
        sp, dp = struct.unpack("!HH", l4[:4])
        out["name"] = f"UDP {sp}→{dp}"
    else:
        out["name"] = f"IP proto {proto}"
    return out


def mqtt(p: bytes) -> dict:
    t = p[0] >> 4
    out = {"name": "MQTT " + MQTT.get(t, str(t)), "keep": t in (12, 13)}
    if t == 3:                                          # PUBLISH: tema
        try:
            i, mult = 1, 0
            while p[i] & 0x80:
                i += 1
            n = int.from_bytes(p[i + 1:i + 3], "big")
            out["tema"] = p[i + 3:i + 3 + n].decode(errors="replace")
            out["name"] += " " + out["tema"]
        except IndexError:
            pass
    return out


def gtpu(b: bytes) -> dict:
    t = b[1]
    if t != 255:
        return {"name": {1: "GTP-U Echo Request", 2: "GTP-U Echo Response", 26: "GTP-U Error Indication", 254: "GTP-U End Marker"}.get(t, f"GTP-U {t}"),
                "keep": t in (1, 2), "bad": t == 26}
    teid = b[4:8].hex()
    p = 8
    if b[0] & 0x07:
        nxt = b[11]
        p = 12
        while nxt and p < len(b):
            n = b[p] * 4
            nxt = b[p + n - 1]
            p += n
    out = ip_inner(b[p:])
    out["TEID"] = teid
    out["name"] = "GTP-U · " + out["name"]
    return out


# ------------------------------------------------------------------------------------------- radio simulada
UU_KIND = {"SC": "RRCConnectionSetupComplete", "UT": "ULInformationTransfer", "UC": "UECapabilityInformation",
           "RC": "RRCConnectionReconfigurationComplete"}


def uu(dport: int, b: bytes) -> dict:
    if dport == 9100:                                   # «<tipo> <rnti> <nas hex>» hacia el RRC de OAI
        try:
            kind, rnti, hx = b.decode().split()[:3]
        except ValueError:
            return {"name": "RRC (simulado)"}
        out = {"name": UU_KIND.get(kind, kind), "RNTI": rnti}
        if len(hx) > 2:
            out.update(nas(bytes.fromhex(hx)))
            if "nas" in out:
                out["name"] += " · " + out["nas"]
        return out
    out = ip_inner(b)
    out["name"] = ("datos ↑ " if dport == 9101 else "datos ↓ ") + out["name"]
    return out


# ------------------------------------------------------------------------------------------- tramas
def frame(data: bytes):
    """Ethernet + IPv4 → lista de (carril origen, carril destino, protocolo, decodificado). Vacía si no interesa."""
    if len(data) < 34 or data[12:14] != b"\x08\x00":
        return []
    ip = data[14:]
    ihl, proto, tot = (ip[0] & 0x0F) * 4, ip[9], int.from_bytes(ip[2:4], "big")
    src, dst = ".".join(map(str, ip[12:16])), ".".join(map(str, ip[16:20]))
    a, b = IP_LANE.get(src), IP_LANE.get(dst)
    if not a or not b:
        return []
    l4 = ip[ihl:tot]
    res = []
    if proto == 132:                                    # SCTP: un mensaje por chunk DATA completo
        sp, dp = struct.unpack("!HH", l4[:4])
        p = 12
        while p + 4 <= len(l4):
            ct, fl, n = l4[p], l4[p + 1], int.from_bytes(l4[p + 2:p + 4], "big")
            if n < 4:
                break
            if ct == 0 and n > 16:
                ppid = int.from_bytes(l4[p + 12:p + 16], "big")
                pl = l4[p + 16:p + n]
                if fl & 0x03 != 0x03:
                    res.append(("SCTP", {"name": "fragmento SCTP"}))
                elif ppid == 18 or 36412 in (sp, dp):
                    res.append(("S1AP", s1ap(pl)))
                elif ppid in (46, 47) or 3868 in (sp, dp):
                    res += [("Diameter", m) for m in diameter(pl)]
            p += (n + 3) & ~3
    elif proto in (6, 17) and len(l4) >= 8:
        sp, dp = struct.unpack("!HH", l4[:4])
        if proto == 6:
            pl = l4[(l4[12] >> 4) * 4:]
            if not pl:
                return []                               # ACK sin datos
            if 3868 in (sp, dp):
                res += [("Diameter", m) for m in diameter(pl)]
            elif 1883 in (sp, dp):
                res.append(("MQTT", mqtt(pl)))
        else:
            pl = l4[8:]
            if 2123 in (sp, dp) and pl:
                res.append(("GTPv2-C", gtpv2(pl)))
            elif 8805 in (sp, dp) and pl:
                res.append(("PFCP", pfcp(pl)))
            elif 2152 in (sp, dp) and len(pl) >= 8:
                res.append(("GTP-U", gtpu(pl)))
            elif {a, b} == {"ue", "enb"} and dp in (9100, 9101, 9102):
                res.append(("Uu", uu(dp, pl)))
    return [(a, b, proto_name, d) for proto_name, d in res if d]


class PcapReader:
    """Lee un pcap que tcpdump sigue escribiendo (-U): devuelve las tramas nuevas en cada llamada."""

    def __init__(self, path):
        self.path, self.pos, self.endian, self.ns, self.link = path, 0, None, False, 1
        self.count = 0                                  # número de trama, igual que en Wireshark

    def read(self):
        out = []
        try:
            with open(self.path, "rb") as f:
                if self.endian is None:
                    h = f.read(24)
                    if len(h) < 24:
                        return out
                    magic = h[:4]
                    self.endian = "<" if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1") else ">"
                    self.ns = magic in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d")
                    self.link = struct.unpack(self.endian + "I", h[20:24])[0]
                    self.pos = 24
                f.seek(self.pos)
                while True:
                    rh = f.read(16)
                    if len(rh) < 16:
                        break
                    sec, frac, incl, _ = struct.unpack(self.endian + "IIII", rh)
                    data = f.read(incl)
                    if len(data) < incl:
                        break
                    self.pos = f.tell()
                    self.count += 1
                    out.append((sec + frac / (1e9 if self.ns else 1e6), data, self.count))
        except FileNotFoundError:
            pass
        return out


def decode(t: float, data: bytes, frame_no: int = 0):
    """Trama → registros listos para el panel."""
    recs = []
    for a, b, proto, d in frame(data):
        d = dict(d)
        name = d.pop("name", proto)
        keep, bad = d.pop("keep", False), d.pop("bad", False)
        if d.get("nas", "").endswith(("reject", "failure")):
            bad = True
        recs.append({"t": t, "a": a, "b": b, "proto": proto, "iface": IFACE.get(tuple(sorted((a, b))), f"{a}-{b}"),
                     "name": name, "keep": keep, "bad": bad, "len": len(data), "frame": frame_no, "info": d})
    return recs
