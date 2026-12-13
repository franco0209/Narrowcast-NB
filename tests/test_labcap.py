"""Decodificador del testigo de red (app/labcap.py) contra tramas reales del Laboratorio.

Las tramas salen de una captura del puente Docker durante un registro, una SIM clonada y un intruso (SIM de prueba del
Laboratorio, sin secretos reales). No necesita dependencias: labcap.py solo usa la biblioteca estándar.
"""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import labcap  # noqa: E402

FRAMES = json.loads((ROOT / "tests/fixtures/labcap_frames.json").read_text(encoding="utf-8"))


class Decodificador(unittest.TestCase):
    def test_tramas_reales(self):
        for f in FRAMES:
            with self.subTest(f["why"]):
                recs = labcap.decode(1.0, bytes.fromhex(f["hex"]), 7)
                rec = next((r for r in recs if r["name"] == f["expect"]["name"]), None)
                self.assertIsNotNone(rec, [r["name"] for r in recs])
                for k in ("iface", "a", "b", "bad", "info"):
                    self.assertEqual(rec[k], f["expect"][k], k)
                self.assertEqual(rec["frame"], 7)

    def test_lo_que_importa_para_la_tesis(self):
        by = {f["expect"]["name"] + str(f["expect"]["info"].get("resultado", "")): f["expect"] for f in FRAMES}
        self.assertEqual(by["Initial UE Message · Attach request"]["info"]["IMSI"], "001010000010001")
        self.assertEqual(by["Create Session Request"]["info"]["RAT"], "EUTRAN-NB-IoT")      # el fork marca el acceso NB-IoT (R2)
        self.assertEqual(by["ULR (Update-Location)"]["info"]["RAT"], "EUTRAN-NB-IoT")
        self.assertTrue(by["AIA (Authentication-Information)5001 usuario desconocido"]["bad"])
        self.assertEqual(by["Uplink NAS Transport · Authentication failure"]["info"]["causa"], "MAC failure")

    def test_temporizadores_psm(self):
        # Attach accept mínimo con T3412 = 22 min (0x36: unidad 1 min × 22), T3324 = 1 min (0x21) y T3412 extendido = 1 h (0x21)
        esm = bytes([0x52, 0x01, 0xC1])
        acc = bytes([0x07, 0x42, 0x01, 0x36, 0x06, 0x20, 0x00, 0xF1, 0x10, 0x00, 0x01]) + len(esm).to_bytes(2, "big") + esm
        acc += bytes([0x6A, 0x01, 0x21, 0x5E, 0x01, 0x21])
        d = labcap.nas(acc)
        self.assertEqual(d["nas"], "Attach accept")
        self.assertEqual(d["T3412"], "22 min")
        self.assertEqual(d["T3324 (PSM)"], "1 min")
        self.assertEqual(d["T3412 extendido"], "1 h")

    def test_pcap_que_crece(self):
        """El lector devuelve solo lo nuevo cada vez, como mientras tcpdump escribe."""
        frames = [bytes.fromhex(f["hex"]) for f in FRAMES[:3]]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.pcap"
            p.write_bytes(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1))
            r = labcap.PcapReader(p)
            self.assertEqual(r.read(), [])
            with p.open("ab") as f:
                for i, fr in enumerate(frames[:2]):
                    f.write(struct.pack("<IIII", 100 + i, 0, len(fr), len(fr)) + fr)
            self.assertEqual([n for _, _, n in r.read()], [1, 2])
            with p.open("ab") as f:
                f.write(struct.pack("<IIII", 200, 0, len(frames[2]), len(frames[2])) + frames[2][:10])   # trama a medias
            self.assertEqual(r.read(), [])
            with p.open("ab") as f:
                f.write(frames[2][10:])
            self.assertEqual([n for _, _, n in r.read()], [3])


if __name__ == "__main__":
    unittest.main()
