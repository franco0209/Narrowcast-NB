"""Prueba de subida NAS con un abonado de banco, sin transmisión RF."""
import argparse
import re
import socket
import struct
import time

from nbtest.enb import run_attach
from nbtest import s1ap, ue
from pycrate_mobile.NASLTE import parse_NASLTE_MO, parse_NASLTE_MT


def cp_attach(imsi):
    # Extiende la capacidad NAS del perfil LTE con el bit CP del octeto 6.
    base = ue.lte_min_attach(imsi)
    pos = 4 + base[3]
    if base[pos] != 2:
        raise ValueError("Longitud inesperada de las capacidades")
    raw = base[:pos] + bytes([6]) + base[pos+1:pos+3] + bytes([0, 0, 0, 4]) + base[pos+3:]
    msg, err = parse_NASLTE_MO(raw)
    if err or raw != msg.to_bytes():
        raise ValueError("Attach inválido")
    cap = msg["UENetCap"]["UENetCap"]
    if cap["CP_CIoT"].get_val() != 1 or cap["S1U_data"].get_val():
        raise ValueError("Capacidades incorrectas")
    return msg.to_bytes()


def packet(ip, payload):
    udp = struct.pack("!HHHH", 49152, 7777, 8+len(payload), 0) + payload
    header = struct.pack("!BBHHHBBH4s4s", 69, 0, 20+len(udp), 1, 0, 64, 17, 0,
                         ip, socket.inet_aton("10.58.0.1"))
    checksum = sum(struct.unpack("!10H", header))
    while checksum >> 16:
        checksum = (checksum & 65535) + (checksum >> 16)
    return header[:10] + struct.pack("!H", checksum ^ 65535) + header[12:] + udp


def test_uplink(mme, user, token):
    if not re.fullmatch(b"NB1-[0-9a-f]{16}", token):
        raise ValueError("Identificador de prueba inválido")
    ue.PROFILES["cp-only"] = cp_attach
    r = run_attach(mme, user, "cp-only", enb_id=0xe00)
    try:
        if not r["accept"]["EPSNetFeat"].to_bytes()[2] & 0x80:
            raise ValueError("El MME no anunció CP-CIoT")
        ip = r["accept"]["ESMContainer"].to_bytes()
        ctx, err = parse_NASLTE_MT(ip[2:])
        if err or len(ctx["PDNAddr"].to_bytes()) != 6:
            raise ValueError("Se requiere una sesión IPv4")
        addr = ctx["PDNAddr"].to_bytes()[-4:]
        print("Attach complete · IPv4", socket.inet_ntoa(addr), flush=True)
        datagram = packet(addr, token)
        esm = bytes([0x52, 0, 235]) + struct.pack("!H", len(datagram)) + datagram
        decoded, error = parse_NASLTE_MO(esm)
        if error or decoded.to_bytes() != esm:
            raise ValueError("No se pudo verificar el contenedor ESM")
        time.sleep(.6)
        r["link"].send(s1ap.uplink_nas(r["mme_ue_id"], 1, r["ue"].protect_ul(esm, 2)))
        print("ESM DATA TRANSPORT enviado por NAS protegido")
        time.sleep(1)
    finally:
        r["link"].close()


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("mme")
    args.add_argument("user")
    args.add_argument("token")
    opt = args.parse_args()
    test_uplink(opt.mme, opt.user, opt.token.encode("ascii"))
