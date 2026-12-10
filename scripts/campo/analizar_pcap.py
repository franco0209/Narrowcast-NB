"""Decodifica una captura del MME (S1AP sobre SCTP, PPID 18) y el NAS que lleva cada mensaje.
Uso: <python con pycrate> analizar_pcap.py <archivo.pcap>
Imprime la secuencia de mensajes y, para cada Attach/TAU Request, las capacidades que declara el UE (lo que el
módulo pide a la red: CP-CIoT, UP-CIoT, S1-U data, PSM, eDRX...). Solo lee NAS sin cifrar o con EEA0."""
import os, struct, sys

AQUI = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "..", "conformance"))
from nbtest.s1ap import dec                                    # noqa: E402  (pycrate S1AP del banco)
from pycrate_mobile.NAS import parse_NASLTE_MO, parse_NASLTE_MT  # noqa: E402

def paquetes(path):
    d = open(path, "rb").read()
    if len(d) < 24: return
    endian = "<" if d[:4] == b"\xd4\xc3\xb2\xa1" else ">"
    linktype = struct.unpack_from(endian + "I", d, 20)[0]
    off = 24
    while off + 16 <= len(d):
        ts_s, ts_us, incl = struct.unpack_from(endian + "III", d, off)[:3]
        p = d[off + 16: off + 16 + incl]; off += 16 + incl
        if linktype == 276:   ip = p[20:] if p[0:2] == b"\x08\x00" else None        # Linux cooked v2
        elif linktype == 113: ip = p[16:] if p[14:16] == b"\x08\x00" else None      # Linux cooked v1
        elif linktype == 1:   ip = p[14:] if p[12:14] == b"\x08\x00" else None      # Ethernet
        else: ip = None
        if ip and len(ip) > 20 and ip[9] == 132:                                     # SCTP
            yield ts_s + ts_us / 1e6, ip[(ip[0] & 0xF) * 4:]

def s1ap_de(sctp):
    i = 12
    while i + 4 <= len(sctp):
        ctype, _, clen = sctp[i], sctp[i + 1], struct.unpack_from(">H", sctp, i + 2)[0]
        if clen < 4: break
        if ctype == 0 and clen > 16 and struct.unpack_from(">I", sctp, i + 12)[0] == 18:   # DATA con PPID 18 (S1AP)
            yield sctp[i + 16: i + clen]
        i += (clen + 3) & ~3

def nas_de(name, ies):
    if 26 in ies: return bytes(ies[26])
    if 24 in ies:                                                                    # NAS dentro del E-RAB (ICS Request)
        try: return bytes(ies[24][0]["value"][1]["nAS-PDU"])
        except Exception: return None
    return None

UE_CAPS = ("CP_CIoT", "UP_CIoT", "S1U_data", "ERw_oPDN", "ePCO", "HC_CP_CIoT", "MultiDRB", "EEA0", "EIA2_128")

def caps_ue(msg):
    """Bits de UE network capability (TS 24.301 9.9.3.34) relevantes para NB-IoT."""
    from pycrate_mobile.TS24301_IE import UENetCap
    v = msg["UENetCap"].to_bytes()[1:]                      # sin el octeto de longitud
    u = UENetCap(); u.from_bytes(v)
    out = {}
    for k in UE_CAPS:
        try: out[k] = u[k].get_val()
        except Exception: out[k] = "(no presente en el IE)"
    return out

def ies_opcionales(msg, nombres):
    out = {}
    for ie in nombres:
        try:
            e = msg[ie]
            out[ie] = "no incluido" if e.get_trans() else e.to_bytes().hex()
        except Exception:
            pass
    return out

def resumen_peticion(msg):
    """Capacidades y peticiones del UE en un Attach o TAU Request."""
    out = {}
    try: out.update({f"UENetCap.{k}": v for k, v in caps_ue(msg).items()})
    except Exception as e: out["UENetCap"] = f"no decodificable ({e})"
    out.update(ies_opcionales(msg, ("MSNetFeatSupp", "T3324", "T3412Ext", "ExtDRXParam", "AddUpdateType")))
    return out

def main(path):
    t0 = None; n = 0
    for ts, sctp in paquetes(path):
        for raw in s1ap_de(sctp):
            try: kind, code, name, ies = dec(raw)
            except Exception as e: print(f"  (S1AP no decodificable: {e})"); continue
            t0 = t0 or ts; n += 1
            linea = f"{ts - t0:7.3f} s  {name}"
            nas = nas_de(name, ies)
            if nas:
                sec = nas[0] >> 4
                inner = nas[6:] if sec in (1, 2, 3, 4) and len(nas) > 6 else nas
                mo = name in ("InitialUEMessage", "UplinkNASTransport")
                msg, err = (parse_NASLTE_MO if mo else parse_NASLTE_MT)(inner)
                linea += f"  [NAS {'UE->red' if mo else 'red->UE'}: {type(msg).__name__ if not err else 'no decodificable (¿cifrado?)'}]"
                print(linea)
                if not err and type(msg).__name__ in ("EMMAttachRequest", "EMMTrackingAreaUpdateRequest"):
                    for k, v in resumen_peticion(msg).items(): print(f"            {k}: {v}")
                if not err and type(msg).__name__ in ("EMMAttachAccept", "EMMTrackingAreaUpdateAccept"):
                    for k, v in ies_opcionales(msg, ("EPSNetFeat", "T3324", "T3412Ext", "ExtDRXParam")).items(): print(f"            concedido {k}: {v}")
                if not err and type(msg).__name__ in ("EMMAttachReject", "EMMTrackingAreaUpdateReject", "EMMServiceReject"):
                    try: print(f"            causa EMM: {msg['EMMCause'].to_bytes()[-1]}")
                    except Exception: pass
            else:
                print(linea)
    if n == 0: print("(sin mensajes S1AP en la captura)")

if __name__ == "__main__":
    main(sys.argv[1])
