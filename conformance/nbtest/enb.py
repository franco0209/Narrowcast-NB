"""eNB emulado: ejecuta un Attach completo contra el MME y devuelve el NAS decodificado de cada paso."""
import time
from . import s1ap
from .sctp import SctpLink, BenchError
from .ue import UE, PROFILES, tau_request
from pycrate_mobile.NASLTE import parse_NASLTE_MT

def _nas_of(ies):
    v = ies.get(26)
    if v is None: raise BenchError("mensaje S1AP sin NAS-PDU")
    return bytes(v)

def _nas_of_ics(ies):
    lst = ies.get(24)
    if not lst: raise BenchError("Initial Context Setup Request sin lista de E-RABs")
    item = lst[0]["value"][1]
    nas = item.get("nAS-PDU")
    if nas is None: raise BenchError("E-RAB del Initial Context Setup Request sin NAS-PDU (Attach Accept)")
    return bytes(nas)

def _next(link, want_name, want_code):
    """Siguiente mensaje S1AP del MME; si no es el esperado es un fallo del banco (precondicion), no una brecha."""
    kind, code, name, ies = s1ap.dec(link.recv())
    if (name, code) != (want_name, want_code):
        raise BenchError(f"se esperaba {want_name} y el MME envio {name} {ies if name in ('ErrorIndication',) else ''}")
    return ies

def run_attach(host, ue_file, profile, enb_id=0x1A2B3, enb_ue_id=1, log=None, stop_at=None):
    """Devuelve dict con: steps (lista), accept (NAS Attach Accept decodificado, texto) y accept_msg (objeto pycrate)."""
    ue = UE(ue_file); steps = []; step = steps.append
    link = SctpLink(host)
    try:
        link.send(s1ap.s1_setup_request(enb_id)); r = s1ap.dec(link.recv())
        if r[2] != "S1SetupResponse": raise BenchError(f"S1 Setup no aceptado: {r[2]}")
        step("S1SetupResponse")
        link.send(s1ap.initial_ue(enb_ue_id, PROFILES[profile](ue.imsi))); step(f"InitialUEMessage(Attach Request, perfil {profile})")
        # --- autenticacion
        ies = _next(link, "DownlinkNASTransport", 11); mme_id = ies[0]
        nas, err = parse_NASLTE_MT(_nas_of(ies))
        if err or type(nas).__name__ != "EMMAuthenticationRequest":
            raise BenchError(f"se esperaba Authentication Request y llego {type(nas).__name__} (err={err})")
        ue.ksi_nibble = int(nas["NAS_KSI"]["V"].get_val()) if "V" in nas["NAS_KSI"]._by_name else int.from_bytes(nas["NAS_KSI"].to_bytes(), "big") & 0xF
        if stop_at == "auth": return {"link": link, "ue": ue, "t0": time.time(), "steps": steps}
        rand = nas["RAND"].to_bytes(); autn = nas["AUTN"].to_bytes()[1:]
        res = ue.authenticate(rand, autn); step("AuthenticationRequest -> verificado AUTN")
        link.send(s1ap.uplink_nas(mme_id, enb_ue_id, ue.auth_response(res))); step("AuthenticationResponse")
        # --- modo de seguridad
        ies = _next(link, "DownlinkNASTransport", 11); raw = _nas_of(ies)
        if raw[0] >> 4 != 3: raise BenchError(f"se esperaba Security Mode Command con cabecera 3, llego {raw[0] >> 4}")
        inner_plain = raw[6:]
        smc, err = parse_NASLTE_MT(inner_plain)
        if err or type(smc).__name__ != "EMMSecurityModeCommand":
            raise BenchError(f"Security Mode Command no decodifica: {type(smc).__name__} err={err}")
        alg = int.from_bytes(smc["NASSecAlgo"].to_bytes(), "big"); eea, eia = alg >> 4, alg & 0xF
        if eea != 0: raise BenchError(f"el MME eligio EEA{eea}; el banco solo soporta EEA0")
        ue.set_algs(eia); ue.check_dl(raw); step(f"SecurityModeCommand EIA{eia}/EEA{eea} -> MAC valido")
        imeisv = (not smc["IMEISVReq"].get_trans()) and (smc["IMEISVReq"].to_bytes()[0] & 0x07) == 1
        link.send(s1ap.uplink_nas(mme_id, enb_ue_id, ue.smc_complete(imeisv))); step("SecurityModeComplete")
        if stop_at == "smc": return {"link": link, "ue": ue, "mme_ue_id": mme_id, "steps": steps}
        # --- contexto inicial
        ies = _next(link, "InitialContextSetupRequest", 9); t_accept = time.time(); raw = _nas_of_ics(ies)
        inner = ue.check_dl(raw)
        acc, err = parse_NASLTE_MT(inner)
        if err or type(acc).__name__ != "EMMAttachAccept":
            raise BenchError(f"se esperaba Attach Accept y llego {type(acc).__name__} err={err}")
        step("InitialContextSetupRequest(Attach Accept) -> MAC valido")
        link.send(s1ap.ics_response(mme_id, enb_ue_id)); step("InitialContextSetupResponse")
        if stop_at == "accept": return {"link": link, "ue": ue, "t0": t_accept, "steps": steps}
        link.send(s1ap.uplink_nas(mme_id, enb_ue_id, ue.attach_complete())); step("AttachComplete")
        guti = acc["GUTI"].to_bytes()[1:] if not acc["GUTI"].get_trans() else None
        return {"steps": steps, "accept": acc, "accept_text": acc.show(), "mme_ue_id": mme_id, "ue": ue, "link": link, "guti": guti}
    except BaseException:
        link.close(); raise

def _removed_sessions():
    import subprocess
    out = subprocess.run("docker logs nb-mme 2>&1 | grep -c 'Removed Session'", shell=True, capture_output=True, text=True).stdout.strip()
    return int(out or 0)

def finish(r, enb_ue_id=1):
    """Detach (switch-off) y cierre: sin esto las sesiones se acumulan en SGW/PGW entre corridas."""
    link, ue = r["link"], r["ue"]
    n_removed = _removed_sessions() if r.get("guti") else None
    try:
        if r.get("guti"):
            link.send(s1ap.uplink_nas(r["mme_ue_id"], enb_ue_id, ue.detach(r["guti"])))
            # esperar a que el MME libere el contexto S1 (si no, el siguiente Attach del mismo IMSI choca con el contexto anterior)
            try:
                for _ in range(8):
                    name = s1ap.dec(link.recv())[2]
                    if name == "UEContextReleaseCommand":
                        link.send(s1ap.release_complete(r["mme_ue_id"], enb_ue_id)); break
            except BenchError: pass
            for _ in range(40):                 # el MME libera el contexto S1 antes de terminar de borrar la sesion en el SGW: esperar a 'Removed Session'
                if _removed_sessions() > n_removed: break
                time.sleep(0.15)
    finally:
        link.close()


def run_tau(r, psm, enb_ue_id=1, edrx=None):
    """TAU sobre la conexion ya registrada. Devuelve el TAU Accept decodificado (objeto pycrate) y su texto."""
    link, ue = r["link"], r["ue"]
    if not r.get("guti"): raise BenchError("el Attach Accept no trajo GUTI: no se puede hacer TAU")
    link.send(s1ap.uplink_nas(r["mme_ue_id"], enb_ue_id, ue.protect_ul(tau_request(r["guti"], ue.ksi_nibble, psm, edrx=edrx), 2)))
    for _ in range(6):                                     # el MME puede enviar antes un EMM Information
        ies = _next(link, "DownlinkNASTransport", 11)
        inner = ue.check_dl(_nas_of(ies))
        acc, err = parse_NASLTE_MT(inner)
        if not err and type(acc).__name__ == "EMMTrackingAreaUpdateAccept": break
        if type(acc).__name__ not in ("EMMInformation",):
            raise BenchError(f"se esperaba TAU Accept y llego {type(acc).__name__} err={err} bytes={inner[:12].hex()}")
    else:
        raise BenchError("no llego el TAU Accept")
    if not acc["GUTI"].get_trans():                       # el MME reasigna GUTI: exige TAU Complete (y cambia el GUTI del detach)
        link.send(s1ap.uplink_nas(r["mme_ue_id"], enb_ue_id, ue.tau_complete()))
        r["guti"] = acc["GUTI"].to_bytes()[1:]
    return acc, acc.show()


def release_ue(r, enb_ue_id=1):
    """El eNB pide liberar el contexto (UE pasa a inactivo): el MME arranca el timer de alcanzabilidad. Devuelve la hora UTC (epoch)."""
    import time
    link = r["link"]
    link.send(s1ap.release_request(r["mme_ue_id"], enb_ue_id))
    for _ in range(6):
        kind, code, name, ies = s1ap.dec(link.recv())
        if name == "UEContextReleaseCommand": break
        if name not in ("DownlinkNASTransport",): raise BenchError(f"se esperaba UEContextReleaseCommand y llego {name}")
    else:
        raise BenchError("no llego UEContextReleaseCommand")
    link.send(s1ap.release_complete(r["mme_ue_id"], enb_ue_id))
    return time.time()


def smf_ip_lines():
    import subprocess
    out = subprocess.run("docker logs nb-pgwc 2>&1 | sed 's/\\x1b\\[[0-9;]*m//g' | grep 'IPv4\\[' ", shell=True, capture_output=True, text=True).stdout
    return out.splitlines()

def ue_ip_from_core(n_before):
    """IP de la sesion NUEVA: espera a que el log del SMF tenga mas lineas 'IPv4[' que n_before (evita tomar la sesion anterior)."""
    import re, time
    for _ in range(25):
        lines = smf_ip_lines()
        if len(lines) > n_before:
            m = re.search(r"IPv4\[([\d.]+)\]", lines[-1])
            if m: return m.group(1)
        time.sleep(0.2)
    raise BenchError("el SMF no registro la sesion nueva del UE")

def downlink_ping_and_watch_paging(r, ip, wait=4.0):
    """Envia un ping desde el PGW-U hacia el UE (dato de bajada -> Downlink Data Notification) y dice si el MME pagino al eNB."""
    import subprocess
    link = r["link"]; old = link.s.gettimeout(); link.s.settimeout(wait)
    subprocess.run(f"docker exec nb-pgwu ping -c1 -W1 {ip}", shell=True, capture_output=True)
    paged = False
    try:
        while True:
            try: name = s1ap.dec(link.recv())[2]
            except BenchError: break                     # tiempo agotado: no llego mas
            if name == "Paging": paged = True; break
    finally:
        link.s.settimeout(old)
    return paged


def seconds_to_retransmission(r, timeout):
    """Segundos desde t0 hasta el siguiente DownlinkNASTransport del MME (retransmision del mensaje sin respuesta); None si no llega."""
    link = r["link"]; link.s.settimeout(timeout)
    try:
        while True:
            name = s1ap.dec(link.recv())[2]
            if name == "DownlinkNASTransport": return round(time.time() - r["t0"], 1)
    except BenchError:
        return None
    finally:
        link.close()


def next_dl_nas(r, timeout=8.0):
    """Siguiente mensaje del MME tras un Attach detenido: (nombre del NAS, objeto pycrate) si es NAS de bajada, o ('InitialContextSetupRequest', None) si el Attach se acepto."""
    link, ue = r["link"], r["ue"]; link.s.settimeout(timeout)
    for _ in range(6):
        name = s1ap.dec(link.recv())
        kind = name[2]
        if kind == "InitialContextSetupRequest": return kind, None
        if kind != "DownlinkNASTransport": continue
        inner = ue.check_dl(_nas_of(name[3]))
        msg, err = parse_NASLTE_MT(inner)
        if not err: return type(msg).__name__, msg
    raise BenchError("no llego un NAS de bajada decodificable")


def tau_from_other_enb(r, new_enb_id, enb_ue_id=2):
    """El UE pasa a reposo en el eNB actual y hace TAU desde OTRO eNB (nueva asociacion S1, InitialUEMessage), con la
    seguridad NAS vigente. Devuelve (nombre del NAS de respuesta, objeto pycrate) y deja el nuevo enlace en r['link2']."""
    ue = r["ue"]
    release_ue(r)
    link = SctpLink(r["link"].s.getpeername()[0]); r["link2"] = link
    link.send(s1ap.s1_setup_request(new_enb_id)); res = s1ap.dec(link.recv())
    if res[2] != "S1SetupResponse": raise BenchError(f"S1 Setup del segundo eNB no aceptado: {res[2]}")
    link.send(s1ap.initial_ue(enb_ue_id, ue.protect_ul(tau_request(r["guti"], ue.ksi_nibble), 1), cell=(new_enb_id << 8) & 0xFFFFFFF))
    for _ in range(6):
        ies = _next(link, "DownlinkNASTransport", 11)
        msg, err = parse_NASLTE_MT(ue.check_dl(_nas_of(ies)))
        name = type(msg).__name__
        if not err and name in ("EMMTrackingAreaUpdateAccept", "EMMTrackingAreaUpdateReject"): return name, msg
    raise BenchError("no llego TAU Accept ni TAU Reject")


def wake_from_idle(r, new_enb_id, how, enb_ue_id=2, t3324=None):
    """UE en reposo que despierta en otro eNB (nueva asociacion S1) con un TAU (how='tau'; si t3324 se pide PSM de nuevo)
    o con un Service Request (how='sr'). Completa el procedimiento y devuelve r2 (link, mme_ue_id) listo para release_ue."""
    ue = r["ue"]
    link = SctpLink(r["link"].s.getpeername()[0])
    link.send(s1ap.s1_setup_request(new_enb_id)); res = s1ap.dec(link.recv())
    if res[2] != "S1SetupResponse": raise BenchError(f"S1 Setup del segundo eNB no aceptado: {res[2]}")
    cell = (new_enb_id << 8) & 0xFFFFFFF
    if how == "tau":
        nas = tau_request(r["guti"], ue.ksi_nibble, psm=t3324 is not None, **({"t3324": t3324} if t3324 is not None else {}))
        link.send(s1ap.initial_ue(enb_ue_id, ue.protect_ul(nas, 1), cell=cell))
        for _ in range(6):
            ies = _next(link, "DownlinkNASTransport", 11)
            msg, err = parse_NASLTE_MT(ue.check_dl(_nas_of(ies)))
            if not err and type(msg).__name__ == "EMMTrackingAreaUpdateAccept": break
        else:
            raise BenchError("no llego el TAU Accept")
        mme_id = ies[0]
        if not msg["GUTI"].get_trans():
            link.send(s1ap.uplink_nas(mme_id, enb_ue_id, ue.protect_ul(bytes([0x07, 0x4A]), 2), cell=cell))
            r["guti"] = msg["GUTI"].to_bytes()[1:]
        r2 = {"link": link, "mme_ue_id": mme_id, "ue": ue, "accept": msg}
    elif how == "sr":
        g = r["guti"]                                   # LV del GUTI: [L, F6, PLMN x3, MMEGI x2, MMEC, M-TMSI x4]
        link.send(s1ap.initial_ue(enb_ue_id, ue.service_request(), cell=cell, s_tmsi=(g[7], g[8:12]), cause="mo-Data"))
        ies = _next(link, "InitialContextSetupRequest", 9)
        mme_id = ies[0]
        link.send(s1ap.ics_response(mme_id, enb_ue_id))
        r2 = {"link": link, "mme_ue_id": mme_id, "ue": ue}
    else:
        raise ValueError(how)
    r["link2"] = link
    return r2
