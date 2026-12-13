#!/usr/bin/env python3
"""NPDSCH y NPDCCH: pilot_shift se ponía a 1 en el símbolo 4 y nunca volvía a 0. En los símbolos 5, 7 y 12 (NRS/CRS con
desplazamiento 0) OAI dejaba libres las subportadoras 3 y 9 en vez de 0 y 6: escribía datos sobre las señales de referencia."""
import re

D = "/opt/oai/openair1/PHY/LTE_TRANSPORT/"
PAT = re.compile(r"if\s*\(l==4 \|\| l==6 \|\| l==11 \|\| l==13\)\s*\{\s*pilot_shift\s*=\s*1;\s*\}")

for name in ("dlsch_modulation_NB_IoT.c", "dci_NB_IoT.c"):
    s = open(D + name, encoding="latin-1").read()
    s, n = PAT.subn("pilot_shift = (l==4 || l==6 || l==11 || l==13); /* Narrowcast-NB */", s)
    if n == 0 and "/* Narrowcast-NB */" in s:
        continue
    assert n == 1, "%s: %d coincidencias" % (name, n)
    open(D + name, "w", encoding="latin-1").write(s)
    print("corregido", name)
