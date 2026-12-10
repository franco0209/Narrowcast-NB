"""UE emulado: construye NAS con pycrate y hace Milenage / KASME / EIA2. Nunca guarda claves en disco ni en logs."""
import json
from CryptoMobile.Milenage import Milenage
from CryptoMobile.CM import EIA2, EEA2
from CryptoMobile import conv
from pycrate_mobile.NASLTE import parse_NASLTE_MO, parse_NASLTE_MT
from .sctp import BenchError

PLMN = b"\x00\xf1\x10"
_ATTACH_LTE_MIN = "0741710809{imsi_digits}02e060{esmlen}{esm}"

def _imsi_id(imsi):
    d = [int(c) for c in imsi]
    out = [(d[0] << 4) | 0x09]
    for a, b in zip(d[1::2], d[2::2]):
        out.append((b << 4) | a)
    return bytes(out)

def lte_min_attach(imsi):
    """Mismo NAS que app/simlab/oai.py:126 (perfil lte-min)."""
    idb = _imsi_id(imsi); esm = bytes([2, 1, 0xD0, 0x11])
    return bytes([0x07, 0x41, 0x71, len(idb)]) + idb + bytes([2, 0xE0, 0x60]) + len(esm).to_bytes(2, "big") + esm

def psm_attach(imsi, t3324=0x1E, t3412ext=0x21):
    """lte-min + PSM: T3324 (60 s: unidad 2 s x 30), T3412 extendido (1 h) y MS network feature support con
    'extended periodic timers' (bit 1 del nibble: lib/nas/eps/types.h:457-461 de Open5GS)."""
    m, err = parse_NASLTE_MO(lte_min_attach(imsi))
    if err: raise BenchError(f"pycrate no decodifica el attach base: {err}")
    ie = m["MSNetFeatSupp"]; ie.set_trans(False); ie["V"].set_val(1)
    m["T3324"].set_trans(False); m["T3324"]["V"].set_val(bytes([t3324]))
    m["T3412Ext"].set_trans(False); m["T3412Ext"]["V"].set_val(bytes([t3412ext]))
    return m.to_bytes()

def edrx_attach(imsi, edrx=0x15):
    """lte-min + Extended DRX parameters (1 octeto: ventana de paging en el nibble alto y valor eDRX en el bajo; TS 24.008 10.5.5.32)."""
    m, err = parse_NASLTE_MO(lte_min_attach(imsi))
    if err: raise BenchError(f"pycrate no decodifica el attach base: {err}")
    m["ExtDRXParam"].set_trans(False); m["ExtDRXParam"]["V"].set_val(bytes([edrx]))
    return m.to_bytes()

def tau_request(guti_lv, ksi_nibble, psm=False, t3324=0x1E, t3412ext=0x21, edrx=None):
    """TAU (tipo 'TA updating') enviado con la conexion activa tras el Attach; con psm=True pide T3324 y T3412 extendido."""
    base = bytes([0x07, 0x48, (ksi_nibble << 4) | 0x00]) + guti_lv
    if not psm and edrx is None: return base
    m, err = parse_NASLTE_MO(base)
    if err: raise BenchError(f"pycrate no decodifica el TAU base: {err}")
    if edrx is not None:
        m["ExtDRXParam"].set_trans(False); m["ExtDRXParam"]["V"].set_val(bytes([edrx]))
    if not psm: return m.to_bytes()
    m["MSNetFeatSupp"].set_trans(False); m["MSNetFeatSupp"]["V"].set_val(1)
    m["T3324"].set_trans(False); m["T3324"]["V"].set_val(bytes([t3324]))
    m["T3412Ext"].set_trans(False); m["T3412Ext"]["V"].set_val(bytes([t3412ext]))
    return m.to_bytes()

PROFILES = {"lte-min": lte_min_attach, "psm": psm_attach, "edrx": edrx_attach}

class UE:
    def __init__(self, path):
        d = json.load(open(path)); self.imsi = d["imsi"]
        self._k = bytes.fromhex(d["k"]); self._opc = bytes.fromhex(d["opc"])
        self.kasme = None; self.knas_int = None; self.ul = 0; self.dl = -1; self.alg_int = 2
    # --- autenticacion
    def authenticate(self, rand, autn):
        mil = Milenage(b"\x00" * 16); mil.set_opc(self._opc)
        res, ck, ik, ak = mil.f2345(self._k, rand)[:4]
        sqn_x_ak = autn[:6]; sqn = bytes(a ^ b for a, b in zip(sqn_x_ak, ak))
        if mil.f1(self._k, rand, sqn, autn[6:8]) != autn[8:16]:
            raise BenchError("AUTN no verifica (MAC-A incorrecto): clave/OPc no coinciden con el HSS")
        self.kasme = conv.conv_401_A2(ck, ik, PLMN, sqn_x_ak)
        return res
    def auth_response(self, res):
        return bytes([0x07, 0x53, len(res)]) + res
    # --- seguridad NAS
    def set_algs(self, eia):
        self.alg_int = eia
        self.knas_int = conv.conv_401_A7(self.kasme, 2, eia)[-16:]
    def _mac(self, count, direction, data):
        if self.alg_int != 2: raise BenchError(f"el banco solo implementa EIA2; el MME eligio EIA{self.alg_int}")
        return EIA2(self.knas_int, count, 0, direction, data)
    def check_dl(self, raw):
        """Verifica el MAC de un mensaje de bajada protegido y devuelve el NAS interno."""
        sec = raw[0] >> 4
        if sec == 0: return raw
        mac, sn, inner = raw[1:5], raw[5], raw[6:]
        # se admite un salto de hasta 3 mensajes (NAS de bajada que el banco descarto sin contar, p. ej. EMM Information);
        # el MAC se verifica con el contador resultante, asi que un salto no oculta un mensaje falso
        for skip in range(4):
            count = self.dl + 1 + skip
            if (count & 0xFF) == sn: break
        else:
            raise BenchError(f"numero de secuencia NAS inesperado: esperado {(self.dl + 1) & 0xFF}, llego {sn}")
        if self._mac(count, 1, bytes([sn]) + inner) != mac:
            raise BenchError("MAC de NAS de bajada invalido")
        self.dl = count
        return inner
    def protect_ul(self, nas, sechdr):
        sn = self.ul & 0xFF
        mac = self._mac(self.ul, 0, bytes([sn]) + nas)
        self.ul += 1
        return bytes([(sechdr << 4) | 0x07]) + mac + bytes([sn]) + nas
    # --- mensajes
    def smc_complete(self, imeisv_requested):
        body = bytes([0x07, 0x5E])
        if imeisv_requested:
            body += bytes([0x23, 0x09, 0x35, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xF1])  # IMEISV de prueba, sin significado
        return self.protect_ul(body, 4)
    def attach_complete(self):
        return self.protect_ul(bytes([0x07, 0x43, 0x00, 0x03, 0x52, 0x00, 0xC2]), 2)
    def tau_complete(self):
        return self.protect_ul(bytes([0x07, 0x4A]), 2)
    def service_request(self):
        """SERVICE REQUEST (TS 24.301 8.2.25): cabecera 1100, KSI + 5 bits de secuencia y MAC corto (2 octetos menos
        significativos del MAC calculado sobre los 2 primeros octetos con el NAS COUNT de subida)."""
        b12 = bytes([0xC7, ((self.ksi_nibble & 0x7) << 5) | (self.ul & 0x1F)])
        mac = self._mac(self.ul, 0, b12)
        self.ul += 1
        return b12 + mac[2:4]
    def detach(self, guti):
        return self.protect_ul(bytes([0x07, 0x45, 0x09]) + guti, 2)   # guti = L+V de la identidad EPS (GUTI)
