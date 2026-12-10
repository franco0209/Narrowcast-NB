"""Codificacion/decodificacion S1AP desde el ASN.1 de pycrate (no se arma a mano)."""
from pycrate_asn1dir import S1AP
from .sctp import BenchError
PDU = S1AP.S1AP_PDU_Descriptions.S1AP_PDU
PLMN = b"\x00\xf1\x10"                         # 001/01

def enc(kind, code, crit, name, ies):
    PDU.set_val((kind, {"procedureCode": code, "criticality": crit,
                        "value": (name, {"protocolIEs": ies})}))
    return PDU.to_aper()

def dec(raw):
    PDU.from_aper(raw)
    kind, v = PDU.get_val()
    return kind, v["procedureCode"], v["value"][0], {ie["id"]: ie["value"][1] for ie in v["value"][1]["protocolIEs"]}

def s1_setup_request(enb_id=0x1A2B3, tac=1):
    return enc("initiatingMessage", 17, "reject", "S1SetupRequest", [
        {"id": 59, "criticality": "reject", "value": ("Global-ENB-ID", {"pLMNidentity": PLMN, "eNB-ID": ("macroENB-ID", (enb_id, 20))})},
        {"id": 64, "criticality": "reject", "value": ("SupportedTAs", [{"tAC": tac.to_bytes(2, "big"), "broadcastPLMNs": [PLMN]}])},
        {"id": 137, "criticality": "ignore", "value": ("PagingDRX", "v64")}])

def _ie(i, crit, name, val): return {"id": i, "criticality": crit, "value": (name, val)}
TAI = {"pLMNidentity": PLMN, "tAC": b"\x00\x01"}

def initial_ue(enb_ue_id, nas, cell=0x1A2B30, s_tmsi=None, cause="mo-Signalling"):
    """s_tmsi = (MMEC, M-TMSI de 4 bytes): lo anade el eNB cuando el UE ya tiene GUTI (p. ej. Service Request, que no lleva identidad)."""
    ies = [_ie(8, "reject", "ENB-UE-S1AP-ID", enb_ue_id), _ie(26, "reject", "NAS-PDU", nas),
           _ie(67, "reject", "TAI", TAI),
           _ie(100, "ignore", "EUTRAN-CGI", {"pLMNidentity": PLMN, "cell-ID": (cell, 28)}),
           _ie(134, "ignore", "RRC-Establishment-Cause", cause)]
    if s_tmsi:
        ies.append(_ie(96, "reject", "S-TMSI", {"mMEC": bytes([s_tmsi[0]]), "m-TMSI": s_tmsi[1]}))
    return enc("initiatingMessage", 12, "ignore", "InitialUEMessage", ies)

def uplink_nas(mme_id, enb_ue_id, nas, cell=0x1A2B30):
    return enc("initiatingMessage", 13, "ignore", "UplinkNASTransport", [
        _ie(0, "reject", "MME-UE-S1AP-ID", mme_id), _ie(8, "reject", "ENB-UE-S1AP-ID", enb_ue_id),
        _ie(26, "reject", "NAS-PDU", nas), _ie(100, "ignore", "EUTRAN-CGI", {"pLMNidentity": PLMN, "cell-ID": (cell, 28)}),
        _ie(67, "ignore", "TAI", TAI)])

def ics_response(mme_id, enb_ue_id, ebi=5, ip=b"\x0a\x2c\x00\x01", teid=b"\x00\x00\x10\x01"):
    PDU.set_val(("successfulOutcome", {"procedureCode": 9, "criticality": "reject", "value": ("InitialContextSetupResponse", {"protocolIEs": [
        _ie(0, "ignore", "MME-UE-S1AP-ID", mme_id), _ie(8, "ignore", "ENB-UE-S1AP-ID", enb_ue_id),
        _ie(51, "ignore", "E-RABSetupListCtxtSURes", [{"id": 50, "criticality": "ignore", "value": ("E-RABSetupItemCtxtSURes",
            {"e-RAB-ID": ebi, "transportLayerAddress": (int.from_bytes(ip, "big"), 32), "gTP-TEID": teid})}])]})}))
    return PDU.to_aper()

def release_request(mme_id, enb_ue_id):
    return enc("initiatingMessage", 18, "ignore", "UEContextReleaseRequest", [
        _ie(0, "reject", "MME-UE-S1AP-ID", mme_id), _ie(8, "reject", "ENB-UE-S1AP-ID", enb_ue_id),
        _ie(2, "ignore", "Cause", ("radioNetwork", "user-inactivity"))])

def release_complete(mme_id, enb_ue_id):
    PDU.set_val(("successfulOutcome", {"procedureCode": 23, "criticality": "reject", "value": ("UEContextReleaseComplete", {"protocolIEs": [
        _ie(0, "ignore", "MME-UE-S1AP-ID", mme_id), _ie(8, "ignore", "ENB-UE-S1AP-ID", enb_ue_id)]})}))
    return PDU.to_aper()
