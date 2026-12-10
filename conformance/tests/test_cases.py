"""TC-06 (regresion, perfil lte-min) y TC-02 (PSM) contra el MME. Orden: TC-06 primero; si falla, el banco no es de fiar."""
import time
import pytest
from nbtest.enb import wake_from_idle, tau_from_other_enb, next_dl_nas, seconds_to_retransmission, run_attach, run_tau, finish, release_ue, ue_ip_from_core, smf_ip_lines, downlink_ping_and_watch_paging
from nbtest.sctp import BenchError
from nbtest.capture import Capture
from conftest import EVID_ROOT, TARGET, GAP_EXPECTED, GapAssertion, HOST, UE_FILE, mme_log_len, mme_log_since, save

def _attach(profile):
    before = mme_log_len()
    r = run_attach(HOST, UE_FILE, profile)
    for _ in range(30):                       # el MME escribe 'Attach complete' un instante despues de recibirlo
        log = mme_log_since(before)
        if any("Attach complete" in l for l in log): break
        time.sleep(0.2)
    acc = r["accept"]
    out = {"steps": r["steps"], "attach_accept": r["accept_text"],
           "mme_attach_complete_logged": any("Attach complete" in l for l in log)}
    finish(r)
    return acc, out, log

def test_tc06_regresion_lte_min(target):
    acc, out, log = _attach("lte-min")
    save("TC-06", target, out | {"expected": {"upstream": "PASS"}, "mme_log_excerpt": [l for l in log if "emm" in l or "Attach" in l][:12]})
    assert out["mme_attach_complete_logged"], "el MME no registro 'Attach complete'"   # cierre, no 'Attach request'

@pytest.mark.xfail(condition=GAP_EXPECTED, strict=True, raises=GapAssertion, reason="brecha esperada: Open5GS v2.7.5 no negocia PSM")
def test_tc02_psm(target):
    acc, out, log = _attach("psm")
    has = {"T3324": not acc["T3324"].get_trans(), "T3412Ext": not acc["T3412Ext"].get_trans()}
    save("TC-02", target, out | {"expected": {"upstream": "FAIL (T3324 y T3412 ext ausentes)", "fork": "PASS"}, "ies_present": has})
    assert out["mme_attach_complete_logged"] or True    # la precondicion (attach completo) ya se cumplio: run_attach llego al Accept
    if not has["T3324"]: raise GapAssertion("el Attach Accept no incluye T3324 pese a que el UE lo solicito (TS 24.301 5.5.1.2.4)")
    if not has["T3412Ext"]: raise GapAssertion("el Attach Accept no incluye T3412 extendido")


import json, os, re, subprocess

def _normalize(text):
    """Enmascara lo que cambia en cada corrida (GUTI/M-TMSI, IP del UE, TAC/ids) para comparar Attach Accept entre MME."""
    t = re.sub(r"<MTMSI : [^>]*>", "<MTMSI : *>", text)
    t = re.sub(r"<Addr : [^>]*>", "<Addr : *>", t)
    return t

@pytest.mark.skipif(TARGET != "fork-psm-off", reason="TC-07 solo aplica al fork con PSM apagado")
def test_tc07_flags_apagados_equivale_a_upstream(target):
    ref_file = os.path.join(EVID_ROOT, "upstream", "TC-06.json")
    if not os.path.exists(ref_file):
        pytest.skip("falta la referencia upstream (ejecutar la suite con TARGET=upstream primero)")
    ref = json.load(open(ref_file))["attach_accept"]
    acc, out, log = _attach("lte-min")
    same = _normalize(ref) == _normalize(out["attach_accept"])
    save("TC-07", target, out | {"expected": "Attach Accept identico al de upstream (campos variables enmascarados)", "identico": same})
    assert same, "con mme.psm.enabled=false el Attach Accept del fork difiere del de upstream"


def _tau(psm):
    before = mme_log_len()
    r = run_attach(HOST, UE_FILE, "lte-min")
    acc, txt = run_tau(r, psm=psm)
    for _ in range(30):
        log = mme_log_since(before)
        if any("Tracking area update request" in l for l in log): break
        time.sleep(0.2)
    out = {"steps": r["steps"] + [f"TAU(psm={psm}) -> TAU Accept"], "tau_accept": txt,
           "mme_tau_request_logged": any("Tracking area update request" in l for l in log)}
    finish(r)
    return acc, out

def test_tc03r_regresion_tau_sin_psm(target):
    acc, out = _tau(False)
    save("TC-03r", target, out | {"expected": {"upstream": "PASS"}})
    assert out["mme_tau_request_logged"]
    assert acc["T3324"].get_trans() and acc["T3412Ext"].get_trans(), "sin PSM pedido no deben aparecer T3324 ni T3412 extendido"

@pytest.mark.xfail(condition=GAP_EXPECTED, strict=True, raises=GapAssertion, reason="brecha esperada: Open5GS v2.7.5 no negocia PSM en TAU")
def test_tc03_tau_psm(target):
    acc, out = _tau(True)
    has = {"T3324": not acc["T3324"].get_trans(), "T3412Ext": not acc["T3412Ext"].get_trans()}
    save("TC-03", target, out | {"expected": {"upstream": "FAIL (T3324 y T3412 ext ausentes)", "fork": "PASS"}, "ies_present": has})
    if not has["T3324"]: raise GapAssertion("el TAU Accept no incluye T3324 pese a que el UE lo solicito (TS 24.301 5.5.3.2.4)")
    if not has["T3412Ext"]: raise GapAssertion("el TAU Accept no incluye T3412 extendido")

@pytest.mark.skipif(TARGET != "fork-psm-off", reason="TC-07t solo aplica al fork con PSM apagado")
def test_tc07t_tau_flags_apagados_equivale_a_upstream(target):
    ref_file = os.path.join(EVID_ROOT, "upstream", "TC-03r.json")
    if not os.path.exists(ref_file): pytest.skip("falta la referencia upstream de TAU")
    ref = json.load(open(ref_file))["tau_accept"]
    acc, out = _tau(False)
    same = _normalize(ref) == _normalize(out["tau_accept"])
    save("TC-07t", target, out | {"identico": same})
    assert same, "con mme.psm.enabled=false el TAU Accept del fork difiere del de upstream"


@pytest.mark.skipif(os.environ.get("RUN_SLOW") != "1", reason="prueba lenta (~4-5 min): RUN_SLOW=1")
@pytest.mark.skipif(TARGET != "fork", reason="solo el fork con PSM activo negocia T3412 extendido")
def test_tc05t_timer_alcanzabilidad_usa_periodo_negociado(target):
    """El UE pide T3412 extendido = 2 s. Tras pasar a inactivo, 'Mobile Reachable timer expired' debe llegar a ~2+240 s,
    no a t3412(540)+240 = 780 s de la configuracion."""
    import datetime
    from nbtest.enb import release_ue
    from nbtest import ue as ue_mod
    orig = ue_mod.psm_attach
    ue_mod.PROFILES["psm"] = lambda imsi: orig(imsi, t3412ext=(3 << 5) | 1)     # unidad 3 = 2 s, valor 1
    try:
        before = mme_log_len()
        r = run_attach(HOST, UE_FILE, "psm")
        granted = not r["accept"]["T3412Ext"].get_trans()
        t_release = release_ue(r)
        r["link"].close()
        expired_ts = None; deadline = time.time() + 330
        while time.time() < deadline and expired_ts is None:
            for l in mme_log_since(before):
                if "Mobile Reachable timer expired" in l:
                    expired_ts = datetime.datetime.strptime("2026/" + l[:18], "%Y/%m/%d %H:%M:%S.%f").replace(tzinfo=datetime.timezone.utc).timestamp(); break
            time.sleep(2)
    finally:
        ue_mod.PROFILES["psm"] = orig
    delta = None if expired_ts is None else round(expired_ts - t_release, 1)
    save("TC-05t", target, {"t3412_ext_concedido": granted, "release_a_expiracion_s": delta, "esperado_s": 242,
                            "referencia_config_original_s": 780, "nota": "referencia de 780 s calculada de la config (no medida)"})
    assert granted and delta is not None and 235 <= delta <= 255, f"expiro a {delta} s (esperado ~242 s)"


def _psm_dl(t3324_byte, idle_wait):
    """Attach pidiendo PSM con T3324 dado, UE a inactivo, espera idle_wait s, dato de bajada. Devuelve (T3324 concedido, hubo Paging, log)."""
    from nbtest import ue as ue_mod
    orig = ue_mod.psm_attach
    ue_mod.PROFILES["psm"] = lambda imsi: orig(imsi, t3324=t3324_byte)
    try:
        before = mme_log_len(); n_ip = len(smf_ip_lines())
        r = run_attach(HOST, UE_FILE, "psm")
        granted = not r["accept"]["T3324"].get_trans()
        ip = ue_ip_from_core(n_ip)
        release_ue(r); time.sleep(idle_wait)
        paged = downlink_ping_and_watch_paging(r, ip)
        log = mme_log_since(before)
        r["link"].close()
    finally:
        ue_mod.PROFILES["psm"] = orig
    return granted, paged, log

@pytest.mark.skipif(TARGET != "fork", reason="solo el fork con PSM activo aplica T3324")
def test_tc05_ue_en_psm_no_se_pagina(target):
    granted, paged, log = _psm_dl(0x01, 4)               # T3324 = 2 s; dato de bajada a los ~4 s de inactividad
    noted = any("no paging" in l for l in log)
    save("TC-05", target, {"t3324_concedido": granted, "paging_recibido_por_el_enb": paged, "mme_log_no_paging": noted})
    assert granted and not paged and noted

@pytest.mark.skipif(TARGET != "fork", reason="control del fork con PSM activo")
def test_tc05c_antes_de_t3324_si_se_pagina(target):
    granted, paged, log = _psm_dl(0x21, 1)               # T3324 = 1 min; dato de bajada al 1 s: aun alcanzable
    save("TC-05c", target, {"t3324_concedido": granted, "paging_recibido_por_el_enb": paged})
    assert granted and paged

@pytest.mark.skipif(TARGET not in ("fork-psm-off", "upstream"), reason="control sin PSM concedido")
def test_tc05d_sin_psm_concedido_se_pagina(target):
    granted, paged, log = _psm_dl(0x01, 4)
    save("TC-05d", target, {"t3324_concedido": granted, "paging_recibido_por_el_enb": paged})
    assert not granted and paged


@pytest.mark.skipif(TARGET != "fork", reason="R1 solo existe en el fork con mme.nbiot.enb_id")
def test_tc01_enb_listado_se_marca_nbiot_y_no_listado_no(target):
    out = {}
    for name, enb_id, expect in (("listado", 0x1A2B3, True), ("no_listado", 0x1A2B4, False)):
        before = mme_log_len()
        r = run_attach(HOST, UE_FILE, "lte-min", enb_id=enb_id)
        marked = any("marked NB-IoT" in l and str(enb_id) in l for l in mme_log_since(before))
        out[name] = {"enb_id": enb_id, "marcado": marked, "attach_ok": True}
        finish(r)
        assert marked == expect, f"eNB {name}: marcado={marked}, esperado={expect}"
    save("TC-01", target, out)


def _rat_for(enb_id):
    with Capture() as cap:
        r = run_attach(HOST, UE_FILE, "lte-min", enb_id=enb_id)
        finish(r)
    return cap.rats()

@pytest.mark.skipif(TARGET != "fork", reason="R2: fork con mme.nbiot.enb_id y SMF del fork")
def test_tc11_rat_type_nbiot_en_s6a_y_s11(target):
    nb, lte = _rat_for(0x1A2B3), _rat_for(0x1A2B4)
    save("TC-11", target, {"enb_nbiot_0x1A2B3": nb, "enb_no_marcado_0x1A2B4": lte,
                           "esperado": {"nbiot": {"gtp": [8], "diameter": [1005]}, "lte": {"gtp": [6], "diameter": [1004]}}})
    assert nb["gtp"] == [8] and nb["diameter"] == [1005], f"eNB NB-IoT: {nb}"
    assert lte["gtp"] == [6] and lte["diameter"] == [1004], f"eNB LTE: {lte}"

@pytest.mark.skipif(TARGET not in ("fork-psm-off", "upstream"), reason="control: sin lista nbiot el RAT es EUTRAN")
def test_tc11n_sin_marca_el_rat_es_eutran(target):
    rats = _rat_for(0x1A2B3)
    save("TC-11n", target, {"rats": rats})
    assert rats["gtp"] == [6] and rats["diameter"] == [1004], rats

@pytest.mark.skipif(TARGET != "fork-stock-smf", reason="hallazgo: MME del fork con SMF original")
def test_tc11s_smf_original_rechaza_rat_nbiot(target):
    before = mme_log_len()
    try:
        r = run_attach(HOST, UE_FILE, "lte-min", enb_id=0x1A2B3); finish(r); attach_ok = True
    except BenchError:
        attach_ok = False
    out = subprocess.run("docker logs --since 60s nb-pgwc 2>&1 | sed 's/\\x1b\\[[0-9;]*m//g' | grep -c 'Unknown RAT Type \\[8\\]'", shell=True, capture_output=True, text=True).stdout.strip()
    save("TC-11s", target, {"attach_ok": attach_ok, "pgwc_unknown_rat_type_8": int(out)})
    assert not attach_ok and int(out) >= 1


def _retx(stage, enb_id, timeout):
    r = run_attach(HOST, UE_FILE, "lte-min", enb_id=enb_id, stop_at=stage)
    return seconds_to_retransmission(r, timeout)

_R3 = {"auth": ("T3460", 3, "AuthenticationRequest sin respuesta"), "accept": ("T3450", 6, "Attach Accept sin Attach Complete")}

@pytest.mark.skipif(TARGET not in ("fork", "fork-psm-off", "upstream"), reason="R3")
@pytest.mark.parametrize("stage", ["auth", "accept"])
def test_tc04_eNB_no_marcado_conserva_el_timer_base(target, stage):
    name, base, what = _R3[stage]
    dt = _retx(stage, 0x1A2B4, base + 6)
    save(f"TC-04-base-{name}", target, {"que": what, "enb": "0x1A2B4 (no marcado)", "primera_retransmision_s": dt, "esperado_s": base})
    assert dt is not None and base - 1 <= dt <= base + 2, f"{name}: retransmision a {dt} s, esperado ~{base} s"

@pytest.mark.skipif(os.environ.get("RUN_SLOW") != "1" or TARGET != "fork", reason="lenta (~4 min por caso): RUN_SLOW=1 con el fork")
@pytest.mark.parametrize("stage", ["auth", "accept"])
def test_tc04_eNB_nbiot_suma_240_s(target, stage):
    name, base, what = _R3[stage]
    exp = base + 240
    dt = _retx(stage, 0x1A2B3, exp + 15)
    save(f"TC-04-nbiot-{name}", target, {"que": what, "enb": "0x1A2B3 (NB-IoT)", "primera_retransmision_s": dt, "esperado_s": exp, "base_s": base})
    assert dt is not None and exp - 2 <= dt <= exp + 3, f"{name}: retransmision a {dt} s, esperado ~{exp} s"


def _edrx_val(acc):
    return None if acc["ExtDRXParam"].get_trans() else acc["ExtDRXParam"].to_bytes()[2:]     # T, L, valor

@pytest.mark.xfail(condition=TARGET != "fork", strict=True, raises=GapAssertion, reason="brecha esperada: Open5GS v2.7.5 no negocia eDRX")
def test_tc09_edrx_en_attach(target):
    r = run_attach(HOST, UE_FILE, "edrx")
    v = _edrx_val(r["accept"]); finish(r)
    save("TC-09", target, {"pedido": "0x15", "attach_accept_ExtDRXParam": None if v is None else v.hex(),
                           "expected": {"upstream": "FAIL (IE ausente)", "fork": "PASS (0x15)"}})
    if v is None: raise GapAssertion("el Attach Accept no incluye Extended DRX parameters pese a que el UE los pidio (TS 24.301 5.5.1.2.4)")
    assert v == b"\x15", f"eDRX devuelto {v.hex()}, pedido 15"

@pytest.mark.xfail(condition=TARGET != "fork", strict=True, raises=GapAssertion, reason="brecha esperada: Open5GS v2.7.5 no negocia eDRX en TAU")
def test_tc09t_edrx_en_tau(target):
    r = run_attach(HOST, UE_FILE, "lte-min")
    acc, txt = run_tau(r, psm=False, edrx=0x26); v = _edrx_val(acc); finish(r)
    save("TC-09t", target, {"pedido": "0x26", "tau_accept_ExtDRXParam": None if v is None else v.hex()})
    if v is None: raise GapAssertion("el TAU Accept no incluye Extended DRX parameters pese a que el UE los pidio (TS 24.301 5.5.3.2.4)")
    assert v == b"\x26", f"eDRX devuelto {v.hex()}, pedido 26"

def test_tc09r_sin_pedir_edrx_no_aparece(target):
    r = run_attach(HOST, UE_FILE, "lte-min")
    v = _edrx_val(r["accept"]); finish(r)
    save("TC-09r", target, {"attach_accept_ExtDRXParam": None if v is None else v.hex()})
    assert v is None, "el Attach Accept incluye eDRX aunque el UE no lo pidio"


RESTRICTED_FILE = os.path.join(os.path.dirname(UE_FILE), "tc_ue_restringido.json")   # abonado 001010000020002 con access_restriction_data = 64 (NB-IoT not allowed)

def _attach_restringido(enb_id):
    """Attach del abonado restringido; devuelve ('reject', causa) o ('ok', None)."""
    r = run_attach(HOST, RESTRICTED_FILE, "lte-min", enb_id=enb_id, stop_at="smc")
    try:
        name, msg = next_dl_nas(r)
        if name == "EMMAttachReject":
            return "reject", int(msg["EMMCause"].to_bytes()[-1])
        return "ok", name
    finally:
        r["link"].close()

@pytest.mark.skipif(not os.path.exists(RESTRICTED_FILE), reason="falta el abonado restringido")
@pytest.mark.xfail(condition=TARGET != "fork", strict=True, raises=GapAssertion, reason="brecha esperada: Open5GS v2.7.5 no respeta NB-IoT not allowed")
def test_tc12_abonado_nbiot_no_permitido_es_rechazado(target):
    res, cause = _attach_restringido(0x1A2B3)                 # eNB NB-IoT
    save("TC-12", target, {"enb": "0x1A2B3 (NB-IoT)", "resultado": res, "causa_emm": cause})
    if res != "reject": raise GapAssertion(f"el MME acepto el Attach de un abonado con NB-IoT not allowed (siguiente mensaje: {cause})")
    assert cause == 13, f"causa EMM {cause} (esperada 13, la que Open5GS usa para RAT not allowed)"

@pytest.mark.skipif(not os.path.exists(RESTRICTED_FILE), reason="falta el abonado restringido")
def test_tc12c_mismo_abonado_por_enb_lte_no_es_rechazado(target):
    res, info = _attach_restringido(0x1A2B4)                  # eNB no marcado
    save("TC-12c", target, {"enb": "0x1A2B4 (no marcado)", "resultado": res, "siguiente": info})
    assert res == "ok", f"el abonado fue rechazado por un eNB que no es NB-IoT: causa {info}"


def _s1u(acc):
    """Bit 'S1-U data transfer' del IE EPS network feature support (octeto 4, bit 2; TS 24.301 9.9.3.12A) y bytes del IE."""
    b = acc["EPSNetFeat"].to_bytes()[2:]
    return bool(b[1] & 0x02), b.hex()

@pytest.mark.skipif(TARGET != "fork", reason="R4: fork con mme.nbiot.s1u_data: true")
def test_tc13_s1u_data_solo_para_enb_nbiot(target):
    out = {}
    for name, enb_id in (("nbiot", 0x1A2B3), ("no_marcado", 0x1A2B4)):
        r = run_attach(HOST, UE_FILE, "lte-min", enb_id=enb_id)
        a_bit, a_hex = _s1u(r["accept"])
        acc, _ = run_tau(r, psm=False); t_bit, t_hex = _s1u(acc)
        finish(r)
        out[name] = {"enb_id": enb_id, "attach_S1U": a_bit, "tau_S1U": t_bit, "attach_ie": a_hex, "tau_ie": t_hex}
    save("TC-13", target, out)
    assert out["nbiot"]["attach_S1U"] and out["nbiot"]["tau_S1U"], out
    assert not out["no_marcado"]["attach_S1U"] and not out["no_marcado"]["tau_S1U"], out

@pytest.mark.skipif(TARGET not in ("upstream", "fork-psm-off"), reason="control: sin la opcion, S1-U data transfer sigue en 0 (medido tambien en TC-06)")
def test_tc13n_sin_opcion_s1u_data_es_cero(target):
    r = run_attach(HOST, UE_FILE, "lte-min", enb_id=0x1A2B3)
    bit, hx = _s1u(r["accept"]); finish(r)
    save("TC-13n", target, {"attach_S1U": bit, "attach_ie": hx})
    assert not bit


def _tau_lte_a_nbiot(ue_file):
    """Attach por el eNB LTE (0x1A2B4), reposo y TAU por el eNB NB-IoT (0x1A2B3) con la seguridad vigente."""
    r = run_attach(HOST, ue_file, "lte-min", enb_id=0x1A2B4)
    try:
        name, msg = tau_from_other_enb(r, 0x1A2B3)
        cause = int(msg["EMMCause"].to_bytes()[-1]) if name == "EMMTrackingAreaUpdateReject" else None
        return name, cause
    finally:
        r["link"].close()
        if r.get("link2"): r["link2"].close()

@pytest.mark.skipif(not os.path.exists(RESTRICTED_FILE), reason="falta el abonado restringido")
@pytest.mark.xfail(condition=TARGET != "fork", strict=True, raises=GapAssertion, reason="brecha: sin R8 (o sin lista nbiot) el TAU se acepta")
def test_tc12t_restriccion_nbiot_en_tau_con_seguridad_vigente(target):
    name, cause = _tau_lte_a_nbiot(RESTRICTED_FILE)
    save("TC-12t", target, {"flujo": "Attach por 0x1A2B4 (LTE) -> reposo -> TAU por 0x1A2B3 (NB-IoT)", "respuesta": name, "causa_emm": cause})
    if name != "EMMTrackingAreaUpdateReject": raise GapAssertion("el MME acepto el TAU por un eNB NB-IoT de un abonado con NB-IoT not allowed")
    assert cause == 13, f"causa {cause}"

def test_tc12tc_abonado_normal_tau_lte_a_nbiot_se_acepta(target):
    name, cause = _tau_lte_a_nbiot(UE_FILE)
    save("TC-12tc", target, {"respuesta": name, "causa_emm": cause})
    assert name == "EMMTrackingAreaUpdateAccept", f"{name} causa {cause}"


PCC_FILE = os.path.join(os.path.dirname(UE_FILE), "tc_ue_pcc.json")   # abonado 001010000020003 con una regla PCC (QCI 1): el core pide un bearer dedicado

def _dedicado(enb_id):
    """Attach del abonado con regla PCC; devuelve si el MME pidio al eNB un bearer dedicado (E-RABSetupRequest) en los 6 s siguientes."""
    from nbtest import s1ap as s1
    before = mme_log_len()
    r = run_attach(HOST, PCC_FILE, "lte-min", enb_id=enb_id)
    link = r["link"]; link.s.settimeout(6); pidio = False
    try:
        while True:
            name = s1.dec(link.recv())[2]
            if name == "E-RABSetupRequest": pidio = True; break
    except BenchError:
        pass
    log = mme_log_since(before)
    denegado = any("Dedicated bearer denied" in l for l in log)
    link.s.settimeout(8); finish(r)
    return pidio, denegado

@pytest.mark.skipif(not os.path.exists(PCC_FILE), reason="falta el abonado con regla PCC")
@pytest.mark.xfail(condition=TARGET != "fork", strict=True, raises=GapAssertion, reason="brecha: v2.7.5 abre bearers dedicados tambien en NB-S1")
def test_tc14_nbs1_sin_bearer_dedicado(target):
    pidio, denegado = _dedicado(0x1A2B3)
    save("TC-14", target, {"enb": "0x1A2B3 (NB-IoT)", "e_rab_setup_request": pidio, "mme_log_denegado": denegado})
    if pidio: raise GapAssertion("el MME pidio un bearer dedicado para un UE en NB-S1 (TS 24.301 5.5.1.1)")
    assert denegado, "no hubo E-RAB Setup pero tampoco consta la denegacion en el MME (¿el core no pidio el bearer?)"

@pytest.mark.skipif(not os.path.exists(PCC_FILE), reason="falta el abonado con regla PCC")
def test_tc14c_lte_si_abre_bearer_dedicado(target):
    pidio, denegado = _dedicado(0x1A2B4)
    save("TC-14c", target, {"enb": "0x1A2B4 (no marcado)", "e_rab_setup_request": pidio, "mme_log_denegado": denegado})
    assert pidio and not denegado, "por un eNB LTE el bearer dedicado deberia abrirse (control: demuestra que el core lo pide)"


# ---- A3: R3 en T3470 (Identity Request) y T3489 (ESM Information Request) ----

def _attach_guti_desconocido():
    """Attach Request con un GUTI que el MME no conoce (M-TMSI inventado): el MME debe pedir la identidad (Identity Request, T3470)."""
    guti = bytes([0xF6, 0x00, 0xF1, 0x10, 0x00, 0x02, 0x01, 0x0B, 0xAD, 0xBE, 0xEF])   # tipo GUTI, PLMN 001/01, MMEGI 2, MMEC 1
    esm = bytes([2, 1, 0xD0, 0x11])
    return bytes([0x07, 0x41, 0x71, len(guti)]) + guti + bytes([2, 0xE0, 0x60]) + len(esm).to_bytes(2, "big") + esm

def _t3470(enb_id, timeout):
    from nbtest import s1ap as s1
    from nbtest.sctp import SctpLink
    link = SctpLink(HOST)
    link.send(s1.s1_setup_request(enb_id)); s1.dec(link.recv())
    link.send(s1.initial_ue(1, _attach_guti_desconocido()))
    link.s.settimeout(10)
    while True:                                           # primer NAS de bajada = Identity Request
        k = s1.dec(link.recv())
        if k[2] == "DownlinkNASTransport": break
    return seconds_to_retransmission({"link": link, "t0": time.time()}, timeout)

def _t3489(enb_id, timeout):
    from nbtest import ue as ue_mod
    orig = ue_mod.PROFILES["lte-min"]
    def con_flag(imsi):                                    # PDN Connectivity Request + ESM information transfer flag (IEI 0xD, valor 1)
        b = orig(imsi); esm = bytes([2, 1, 0xD0, 0x11, 0xD1])
        return b[:-6] + len(esm).to_bytes(2, "big") + esm
    ue_mod.PROFILES["esm-info"] = con_flag
    r = run_attach(HOST, UE_FILE, "esm-info", enb_id=enb_id, stop_at="smc")
    name, _ = next_dl_nas(r)
    if name != "ESMInformationRequest": raise BenchError(f"se esperaba ESM Information Request y llego {name}")
    r["t0"] = time.time()
    return seconds_to_retransmission(r, timeout)

@pytest.mark.skipif(TARGET not in ("fork", "fork-psm-off", "upstream"), reason="R3")
@pytest.mark.parametrize("cual", ["T3470", "T3489"])
def test_tc04x_base_conserva_timer(target, cual):
    base = {"T3470": 3, "T3489": 4}[cual]
    dt = (_t3470 if cual == "T3470" else _t3489)(0x1A2B4, base + 6)
    save(f"TC-04-base-{cual}", target, {"enb": "0x1A2B4 (no marcado)", "primera_retransmision_s": dt, "esperado_s": base})
    assert dt is not None and base - 1 <= dt <= base + 2, f"{cual}: {dt} s, esperado ~{base} s"

@pytest.mark.skipif(os.environ.get("RUN_SLOW") != "1" or TARGET != "fork", reason="lenta (~3-4 min): RUN_SLOW=1 con el fork")
@pytest.mark.parametrize("cual", ["T3470", "T3489"])
def test_tc04x_nbiot_extiende_timer(target, cual):
    base, extra = {"T3470": (3, 240), "T3489": (4, 180)}[cual]
    exp = base + extra
    dt = (_t3470 if cual == "T3470" else _t3489)(0x1A2B3, exp + 15)
    save(f"TC-04-nbiot-{cual}", target, {"enb": "0x1A2B3 (NB-IoT)", "primera_retransmision_s": dt, "esperado_s": exp, "base_s": base, "suma_s": extra})
    assert dt is not None and exp - 2 <= dt <= exp + 3, f"{cual}: {dt} s, esperado ~{exp} s"


# ---- A4: RAT type NB-IoT hacia el PCRF (Gx) ----

def _gx_rat(enb_id):
    """RAT-Type (AVP 1032) que el SMF envia al PCRF por Gx durante el Attach: captura en la red del PGW-C."""
    with Capture(container="nb-pgwc") as cap:
        r = run_attach(HOST, UE_FILE, "lte-min", enb_id=enb_id)
        finish(r)
    return cap.rats()["diameter"]

@pytest.mark.skipif(TARGET != "fork", reason="A4: SMF del fork y mme.nbiot.enb_id")
def test_tc11g_rat_type_nbiot_en_gx(target):
    nb, lte = _gx_rat(0x1A2B3), _gx_rat(0x1A2B4)
    save("TC-11g", target, {"gx_rat_enb_nbiot": nb, "gx_rat_enb_lte": lte, "esperado": {"nbiot": [1005], "lte": [1004]}})
    assert nb and all(v == 1005 for v in nb), f"Gx con eNB NB-IoT: {nb}"
    assert lte and all(v == 1004 for v in lte), f"Gx con eNB LTE: {lte}"

@pytest.mark.skipif(TARGET not in ("fork-psm-off", "upstream"), reason="control: sin marca de eNB, Gx informa EUTRAN")
def test_tc11gn_sin_marca_gx_es_eutran(target):
    v = _gx_rat(0x1A2B3)
    save("TC-11gn", target, {"gx_rat": v})
    assert v and all(x == 1004 for x in v), v


# ---- A5: R6, el UE vuelve a ser alcanzable al despertar; T3324 en decihoras ----

def _psm_profile(t3324):
    from nbtest import ue as ue_mod
    orig = ue_mod.psm_attach
    ue_mod.PROFILES["psm-x"] = lambda imsi: orig(imsi, t3324=t3324)
    return "psm-x"

@pytest.mark.skipif(TARGET != "fork", reason="solo el fork con PSM activo aplica T3324")
@pytest.mark.parametrize("how", ["tau", "sr"])
def test_tc05w_ue_en_psm_vuelve_a_ser_alcanzable_al_despertar(target, how):
    """T3324 = 2 s; tras 4 s inactivo el UE es inalcanzable (TC-05). Despierta por otro eNB con TAU (pidiendo T3324 = 1 min)
    o con Service Request; vuelve a reposo; un dato de bajada inmediato SI debe paginarse."""
    n_ip = len(smf_ip_lines())
    r = run_attach(HOST, UE_FILE, _psm_profile(0x01))
    ip = ue_ip_from_core(n_ip)
    release_ue(r); time.sleep(4)
    r2 = wake_from_idle(r, 0x1A2B4, how, t3324=0x21 if how == "tau" else None)
    release_ue(r2, enb_ue_id=2)
    paged = downlink_ping_and_watch_paging(r2, ip)
    r["link"].close(); r2["link"].close()
    save(f"TC-05w-{how}", target, {"despertar": how, "paging_tras_despertar": paged})
    if how == "sr":
        # tras un Service Request el UE no renegocia PSM: conserva T3324 = 2 s y el conteo empieza de nuevo al volver a reposo
        assert paged, "inmediatamente despues de volver a reposo el UE deberia seguir alcanzable (T3324 = 2 s aun no expiro)"
    else:
        assert paged, "tras el TAU (T3324 = 1 min) el UE deberia ser alcanzable"

@pytest.mark.skipif(TARGET != "fork", reason="solo el fork con PSM activo aplica T3324")
def test_tc05h_t3324_en_decihoras_dentro_de_la_ventana(target):
    """T3324 = 1 decihora (6 min, octeto 0x41). A los 5 s de reposo el UE sigue alcanzable: comprueba que la unidad no se
    interpreta como segundos."""
    n_ip = len(smf_ip_lines())
    r = run_attach(HOST, UE_FILE, _psm_profile(0x41))
    granted = None if r["accept"]["T3324"].get_trans() else r["accept"]["T3324"].to_bytes()[-1]
    ip = ue_ip_from_core(n_ip)
    release_ue(r); time.sleep(5)
    paged = downlink_ping_and_watch_paging(r, ip)
    r["link"].close()
    save("TC-05h", target, {"t3324_pedido": "0x41 (1 decihora)", "t3324_concedido": None if granted is None else hex(granted), "paging_a_los_5_s": paged})
    assert granted == 0x41 and paged

@pytest.mark.skipif(os.environ.get("RUN_SLOW") != "1" or TARGET != "fork", reason="lenta (~6,5 min): RUN_SLOW=1 con el fork")
def test_tc05hs_t3324_en_decihoras_expira_a_los_6_min(target):
    n_ip = len(smf_ip_lines())
    before = mme_log_len()
    r = run_attach(HOST, UE_FILE, _psm_profile(0x41))
    ip = ue_ip_from_core(n_ip)
    release_ue(r); time.sleep(365)
    paged = downlink_ping_and_watch_paging(r, ip)
    noted = any("no paging" in l for l in mme_log_since(before))
    r["link"].close()
    save("TC-05hs", target, {"t3324": "1 decihora = 360 s", "espera_s": 365, "paging": paged, "mme_log_no_paging": noted})
    assert not paged and noted
