"""La imagen de OAI que compose usa por defecto es la que scripts/campo/imagen.sh construye y verifica."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Versiones(unittest.TestCase):
    def test_compose_usa_la_imagen_de_campo(self):
        rev = re.search(r"^rev=([0-9a-f]{40})$", (ROOT / "scripts/campo/imagen.sh").read_text(), re.M).group(1)
        esperada = f"narrowcast-nb/oai-nbiot:campo-{rev[:7]}"
        compose = (ROOT / "compose.yaml").read_text()
        for servicio in ("enb-nbiot", "oai-lab"):
            bloque = re.search(rf"^  {servicio}:\n(.*?)(?=^  \S|\Z)", compose, re.M | re.S).group(1)
            imagen = re.search(r"image: \$\{OAI_IMAGE:-([^}]+)\}", bloque).group(1)
            self.assertEqual(imagen, esperada, servicio)


if __name__ == "__main__":
    unittest.main()
