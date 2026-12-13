# -*- coding: utf-8 -*-
"""Corrección del SIB1-NB de OAI (develop-nb-iot): freqBandIndicator según la banda configurada.

El SIB1 que se transmite lo genera do_SIB1_NB_IoT_x(), llamado desde output_handler_NB_IoT.c con valores escritos a mano
(208, 93, 1, 3584, 28, 2). La función ya sustituye MCC y MNC por los de la configuración, pero no la banda: se anunciaba
siempre la 28. Se guarda la banda del .conf en do_SIB1_NB_IoT() (init) y se usa en do_SIB1_NB_IoT_x().
TAC (1) y cell_identity (3584 = 0xe00) siguen fijos y hoy coinciden con la plantilla del eNB.
Además enb_app.c no copiaba N_RB_DL a la configuración de RRC (llegaba 0), así que el cálculo de eutra-CRS-SequenceInfo de
patch-nbiot-mib.py caía siempre en el 8 original, sin avisar. Se copia junto a la banda.
Es idempotente y falla (código 1) si el texto esperado no está.
"""
import re
import sys

P = "/opt/oai/openair2/RRC/LITE/MESSAGES/asn1_msg_NB_IoT.c"
s = open(P, encoding="latin-1").read()
A = "/opt/oai/openair2/ENB_APP/enb_app.c"
app = open(A, encoding="latin-1").read()
if "(Narrowcast-NB)" not in app:
    app, n = re.subn(r"(\n([ \t]*)RRC_CONFIGURATION_REQ \(msg_p\)\.eutra_band\[CC_id\][ \t]*=[^\n]*;)",
                     r"\1\n\2RRC_CONFIGURATION_REQ (msg_p).N_RB_DL[CC_id] = enb_properties->properties[enb_id]->N_RB_DL[CC_id]; /* (Narrowcast-NB) */", app)
    if n != 1:
        sys.exit("no se encontro la asignacion de eutra_band en enb_app.c (n=%d)" % n)
    open(A, "w", encoding="latin-1").write(app)
    print("enb_app: N_RB_DL copiado a la configuracion de RRC")
if "BAND_NB_IoT" in s:
    print("SIB1-NB: ya corregido")
    sys.exit(0)

init = s.find("uint8_t do_SIB1_NB_IoT(")
run = s.find("uint8_t do_SIB1_NB_IoT_x(")
end = s.find("uint8_t do_SIB23_NB_IoT(")
if not 0 <= init < run < end:
    sys.exit("no se encontraron las funciones de SIB1 en el orden esperado")

a, b, c, d = s[:init], s[init:run], s[run:end], s[end:]
b, n1 = re.subn(r"(\n[ \t]*MCC_NB_IoT = configuration->mcc;)", r"\n  BAND_NB_IoT = configuration->eutra_band[CC_id]; /* (Narrowcast-NB) */\1", b)
c, n2 = re.subn(r"(\n[ \t]*mnc = MNC_NB_IoT;)", r"\1\n  band = BAND_NB_IoT; /* (Narrowcast-NB): la llamada pasa 28 fijo */", c)
if n1 != 1 or n2 != 1:
    sys.exit("no se encontraron los fragmentos esperados (init=%d, runtime=%d)" % (n1, n2))
open(P, "w", encoding="latin-1").write(a + "static uint16_t BAND_NB_IoT = 0; /* (Narrowcast-NB) */\n" + b + c + d)
print("SIB1-NB: freqBandIndicator = banda configurada")
