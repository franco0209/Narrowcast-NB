"""Pruebas sin USRP. La sesión integrada solo utiliza dobles locales."""
import json
import struct
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAMPO = ROOT / "scripts/campo"
sys.path.insert(0, str(CAMPO))
from diagnostico import diagnosticar, informe

S1 = "[S1AP][I][s1ap_eNB_handle_s1_setup_response] servedPLMNs.list.count 1\n"
RAR = "[RA scheduler][MSG2] RARDCI 256-257 RAR 262-262 MSG3 275-282\n"
RX = "[recv] X300 UHD RX error: 3332/7680 samples, first=123, last=1000, valid=1, code=8, overflow"


class Campo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)

    def analizar(self, enb="", mme="", modem="", hitos=""):
        for nombre, texto in (("enb.log", enb), ("mme.log", mme),
                              ("modem.log", modem), ("hitos.txt", hitos)):
            (self.d / nombre).write_text(texto)
        return diagnosticar(self.d)

    def test_traza_uhd(self):
        def fila(inicio, fin, evento, tx):
            return struct.pack("<5q4i", inicio, fin, 0, 0, -1, 7680, evento, 7, tx)
        ruta = self.d / "nb-trace.bin"
        ruta.write_bytes(fila(10, 1000, 0, 0) + fila(3000, 4000, 2, 1)
                         + fila(4500, 6000, 8, 0) + bytes(56))
        t = self.analizar()["traza"]
        self.assertEqual(t["tx"], {"codigo": 2, "fin_ns": 4000, "desde_rx_us": 2.0})
        self.assertEqual(t["rx_menos_tx_us"], 2.0)
        ruta.write_bytes(b"corta")
        self.assertIn("error", self.analizar()["traza"])

    def test_x300(self):
        for codigo, motivo in ((1, "TIMEOUT"), (8, "OVERFLOW"), (12, "ALIGNMENT")):
            e = "\x1b[31m" + RX.replace("code=8", "code=" + str(codigo)) + "\x1b[0m\nexit_fun"
            x = self.analizar(e)
            self.assertEqual(x["estado"], "RX " + motivo)
            self.assertEqual(x["rx"]["muestras"], 3332)
        for motivo in ("timestamp discontinuity", "RX retry deadline", "missing timestamp"):
            x = self.analizar(RX.replace("UHD RX error", motivo).replace("code=8", "code=0"))
            self.assertEqual(x["rx"]["motivo"], motivo)

    def test_rafaga_uhd(self):
        x = self.analizar("U" + "L" * 150 + "D" + RX + "\n" + "L" * 45)
        self.assertEqual(x["racha_l_max"], 150)
        self.assertEqual(x["estado"], "RX OVERFLOW")
        self.assertTrue(any("temporización TX" in a for a in x["avisos"]))
        self.assertEqual(self.analizar("L" * 31)["racha_l_max"], 0)

    def test_legacy(self):
        x = self.analizar("rx_rf: Asked for 7680 samples, got 3036 from USRP")
        self.assertEqual(x["rx"]["muestras"], 3036)

    def test_red(self):
        (self.d / "red_despues.txt").write_text("rx_dropped 10\n")
        self.assertIsNone(self.analizar()["nic"])
        (self.d / "red_antes.txt").write_text("rx_dropped 6\n")
        self.assertEqual(self.analizar()["nic"], {"rx_dropped": 4})

    def test_cierre(self):
        h = "23:59:59 inicio de emisión\n00:00:01 rf-run terminó con código 0"
        x = self.analizar(S1, hitos=h)
        self.assertEqual(x["estado"], "FIN ANTICIPADO")
        self.assertEqual(x["duracion_s"], 2)
        self.assertEqual(self.analizar("exit_fun")["estado"], "ABORTO OAI")
        self.assertEqual(self.analizar(hitos="ABORTADO: barrido")["estado"], "BARRIDO BLOQUEADO")

    def test_no_confundir_sctp_con_s1(self):
        x = self.analizar("Starting SCTP", mme="eNB-S1 accepted")
        self.assertEqual(x["estado"], "S1 SIN CONFIRMAR")

    def test_acceso(self):
        e = S1 + "detection !!!   at frame 32\n"
        self.assertEqual(self.analizar(e)["estado"], "NPRACH SIN RAR")
        e += RAR + "MSG3 process at PHY\n NPUSCH NOT OK\n"
        self.assertEqual(self.analizar(e)["estado"], "MSG3 SIN CONFIRMAR")
        e += "NPUSCH OK\nunknown MSG3 format for NB-IoT for current test\n"
        self.assertEqual(self.analizar(e)["estado"], "MSG3 NO RECONOCIDO")
        e += "Receive MSG3 T-CRNTI 257 Preamble Index 0\nhandling MSG4 or ue-spec data\n"
        self.assertEqual(self.analizar(e)["estado"], "MSG3 SIN MSG4 CONFIRMADO")
        e += "[RA scheduler][MSG4] UE:101 MSG4DCI 1-2 MSG4 3-4 HARQ 6-7\n"
        self.assertEqual(self.analizar(e)["estado"], "MSG4 SIN CIERRE RRC")
        self.assertEqual(self.analizar(e + "RRCConnectionSetupComplete-NB")["estado"],
                         "RRC SIN NAS CONFIRMADO")

    def test_nas_privacidad(self):
        for archivo, estado in (("solo_attach_request", "NAS SIN CIERRE"),
                                ("attach_completo", "ATTACH COMPLETO EN RED")):
            mme = (ROOT / "tests/fixtures" / ("mme_" + archivo + ".log")).read_text()
            x = self.analizar(S1, mme, "+CEREG: 2,2 | +CSQ: 99,99\n+CEREG: 2,1 | +CSQ: 24,0")
            self.assertEqual(x["estado"], estado)
            self.assertEqual(x["csq_rango"], [24, 24])
            self.assertEqual(x["cereg"], 1)
            self.assertNotIn("001010000010001", json.dumps(x) + "".join(informe(x)))
        (self.d / "s1ap.txt").write_text("EMMAttachRequest\nEMMAttachReject\n causa EMM: 11")
        x = self.analizar(S1, "Attach request")
        self.assertEqual(x["estado"], "ATTACH RECHAZADO")
        self.assertEqual(x["causa_emm"], 11)

    def test_modem(self):
        self.assertEqual(self.analizar(S1)["estado"], "SIN SONDEO CEREG")
        self.assertEqual(self.analizar(S1, modem="+CEREG: 2,3")["estado"], "DENEGADO SEGÚN MÓDEM")
        self.assertEqual(self.analizar(S1, modem="+CEREG: 2,2 | +CSQ: 24,99")["estado"],
                         "SIN NPRACH OBSERVADO")

    def test_oom(self):
        (self.d / "contenedor.txt").write_text("exit=137 oom=true")
        self.assertEqual(self.analizar(S1)["estado"], "MEMORIA AGOTADA")

    def test_opcion_mal_escrita(self):
        campo = self.d / "scripts/campo"
        campo.mkdir(parents=True)
        shutil.copy2(CAMPO / "prueba-completa.sh", campo)
        res = subprocess.run([campo / "prueba-completa.sh", "--ensayoo"], stdout=subprocess.PIPE)
        self.assertEqual(res.returncode, 64)

    def test_corte_programado(self):
        x = self.analizar(S1 + "Sesión cortada por límite de 60 s", modem="+CEREG: 2,2",
                          hitos="rf-run terminó con código 124")
        self.assertEqual(x["limite_s"], 60)
        self.assertEqual(x["estado"], "SIN NPRACH OBSERVADO")

    def test_sesion_simulada(self):
        scripts = self.d / "scripts"
        campo = scripts / "campo"
        campo.mkdir(parents=True)
        for nombre in ("sesion.sh", "analizar.sh", "diagnostico.py"):
            shutil.copy2(CAMPO / nombre, campo)
        (self.d / "data").mkdir()
        (self.d / "data/rf-plan.yaml").write_text("duracion_max_s: 60\n")

        def doble(path, body):
            path.write_text("#!/bin/bash\n" + body + "\n")
            path.chmod(0o755)

        doble(self.d / "docker", 'echo "$@" >>acciones; [[ "$*" == *State.Running* ]] && echo false; exit 0')
        doble(campo / "barrido.sh", "echo LIBRE")
        doble(scripts / "rf-run.sh", "echo '" + S1 + RX + "'; exit 42")
        env = dict(PATH=str(self.d) + ":/usr/bin:/bin", MODEM_PORT=str(self.d / "ausente"))
        res = subprocess.run([campo / "sesion.sh"], env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, timeout=12)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("stop -t 3 nb-enb-nbiot", (self.d / "acciones").read_text())
        d = next((self.d / "data/campo").glob("sesion-*"))
        self.assertEqual(json.loads((d / "diagnostico.json").read_text())["codigo"], 42)
        self.assertIn("RX OVERFLOW", (d / "diagnostico.txt").read_text())
        self.assertTrue((d / "resumen.md").is_file())


if __name__ == "__main__":
    unittest.main()
