"""Referencia cruzada: la criptografia del banco (CryptoMobile) debe coincidir con app/simlab/crypto.py del repo, que ya
funciona contra este MME. Importa el repo en solo lectura (sin escribir bytecode)."""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.expanduser(os.environ.get("NARROWCAST_DIR", os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", ".."))), "app"))
from simlab import crypto as R
from CryptoMobile import conv
from CryptoMobile.CM import EIA2
from CryptoMobile.Milenage import Milenage

def test_milenage_kasme_eia2_coinciden_con_simlab():
    k, opc, rand, sx, P = os.urandom(16), os.urandom(16), os.urandom(16), os.urandom(6), b"\x00\xf1\x10"
    r = R.milenage(k, opc, rand); m = Milenage(b"\0" * 16); m.set_opc(opc); o = m.f2345(k, rand)
    assert (o[0], o[1], o[2], o[3]) == (r["res"], r["ck"], r["ik"], r["ak"])
    ka = R.kasme(r["ck"], r["ik"], P, sx); assert conv.conv_401_A2(o[1], o[2], P, sx) == ka
    ki = R.nas_key(ka, 2, 2); assert conv.conv_401_A7(ka, 2, 2)[-16:] == ki
    d = os.urandom(24)
    assert R.eia2(ki, 5, 1, d) == EIA2(ki, 5, 0, 1, d) and R.eia2(ki, 7, 0, d) == EIA2(ki, 7, 0, 0, d)
