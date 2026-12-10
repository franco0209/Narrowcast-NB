"""Corrección del MIB-NB de OAI (develop-nb-iot): eutra-CRS-SequenceInfo coherente con el PRB del ancla NB-IoT.

La capa física de OAI pone la portadora NB-IoT (NPSS, NSSS, NPBCH, SIB) en el PRB 22 de la portadora LTE, fijo en
phy_procedures_lte_eNb_NB_IoT.c (RB_IoT_ID=22). El MIB-NB, en cambio, anuncia eutra-CRS-SequenceInfo = 8, fijo y con un
TODO. Según TS 36.213 Tabla 16.0-1, ese campo identifica el PRB del ancla como n'_PRB = n_PRB - floor(N_RB_DL/2):
valores 0-17 para N_RB_DL par y 18-31 para impar. El 8 corresponde a n'_PRB = -6 con un ancho de banda par, mientras
que con 25 PRB y el PRB 22, n'_PRB vale +10 (valor 26). El terminal deduce de ese campo la secuencia y la posición
de la CRS de LTE alrededor del ancla.

La corrección calcula el valor a partir de N_RB_DL y del PRB que usa la capa física. Si el PRB no es un ancla válida
para ese ancho de banda (por ejemplo, 50 PRB: el PRB 22 queda a 50 kHz de la rejilla de 100 kHz y ningún terminal
lo encuentra), lo registra como error y deja el 8 original. config_NB_IoT.c copiaba ese mismo campo como si fuera el
número de PRB; se pone el PRB 22. Es idempotente y falla (código 1) si el texto esperado no está.
"""
import sys

PHY = "/opt/oai/openair1/SCHED/phy_procedures_lte_eNb_NB_IoT.c"
MIB = "/opt/oai/openair2/RRC/LITE/MESSAGES/asn1_msg_NB_IoT.c"
MARK = "(Narrowcast-NB)"

# La capa física debe seguir usando el PRB 22: el MIB se calcula con ese mismo valor.
if open(PHY, encoding="latin-1").read().count("RB_IoT_ID=22;") != 1:
    sys.exit("phy_procedures_lte_eNb_NB_IoT.c ya no usa RB_IoT_ID=22: revisar el PRB del ancla antes de corregir el MIB")

OLD = ("mib_NB_IoT->message.operationModeInfo_r13.choice.inband_SamePCI_r13.eutra_CRS_SequenceInfo_r13 = 8;"
       "      /// TODO: take into account RB_index of NB-IoT")
NEW = ("mib_NB_IoT->message.operationModeInfo_r13.choice.inband_SamePCI_r13.eutra_CRS_SequenceInfo_r13 = "
       "nbiot_crs_seq_info(N_RB_DL, NBIOT_ANCHOR_PRB); /* TS 36.213 Tabla 16.0-1 " + MARK + " */")


FUNC = """
/* Ancla NB-IoT in-band " + MARK + ": PRB que usa la capa fisica (RB_IoT_ID en phy_procedures_lte_eNb_NB_IoT.c). */
#define NBIOT_ANCHOR_PRB 22
/* eutra-CRS-SequenceInfo segun TS 36.213 Tabla 16.0-1: n'_PRB = n_PRB - floor(N_RB_DL/2). */
/* La llamada periodica (output_handler_NB_IoT.c) pasa N_RB_DL=1; vale el de la configuracion (init_SI), que llega primero. */
static long nbiot_crs_seq_info(uint16_t n_rb_arg, int prb)
{
  static uint16_t n_rb_cfg = 0;
  uint16_t n_rb_dl;
  if (n_rb_arg >= 6) n_rb_cfg = n_rb_arg;
  n_rb_dl = n_rb_cfg ? n_rb_cfg : n_rb_arg;
  static const int par[18]   = {-46,-41,-36,-31,-26,-21,-16,-11,-6,5,10,15,20,25,30,35,40,45};
  static const int impar[14] = {-35,-30,-25,-20,-15,-10,-5,5,10,15,20,25,30,35};
  int np = prb - (int)(n_rb_dl / 2), i;
  if (n_rb_dl % 2 == 0) { for (i = 0; i < 18; i++) if (par[i] == np) return i; }
  else                  { for (i = 0; i < 14; i++) if (impar[i] == np) return 18 + i; }
  if (n_rb_arg >= 6) LOG_E(RRC, "[NB-IoT] PRB %d no es un ancla valida con N_RB_DL=%d (fuera de la rejilla de 100 kHz): "
             "ningun terminal encontrara la celda. Usar N_RB_DL=25.\\n", prb, n_rb_dl);
  return 8; /* valor original de OAI: el laboratorio sin radio (50 PRB) queda igual que antes */
}
""".replace('" + MARK + "', MARK)

ANCHOR = "/*do_MIB_NB_NB_IoT*/"

# config_NB_IoT.c copiaba eutra-CRS-SequenceInfo en nb_iot_config.prb_index: son magnitudes distintas. Se pone el PRB.
CFG = "/opt/oai/openair2/LAYER2/MAC/config_NB_IoT.c"
CFG_OLD = ("cfg->nb_iot_config.prb_index.value       = "
           "mib_NB_IoT->message.operationModeInfo_r13.choice.inband_SamePCI_r13.eutra_CRS_SequenceInfo_r13;")
CFG_NEW = "cfg->nb_iot_config.prb_index.value       = 22; /* PRB del ancla, igual que RB_IoT_ID de la capa fisica " + MARK + " */"
c = open(CFG, encoding="latin-1").read()
if MARK in c:
    print("config_NB_IoT: ya corregido")
elif c.count(CFG_OLD) == 1:
    open(CFG, "w", encoding="latin-1").write(c.replace(CFG_OLD, CFG_NEW))
    print("config_NB_IoT: prb_index = 22")
else:
    sys.exit("no se encontro el fragmento esperado en config_NB_IoT.c")

s = open(MIB, encoding="latin-1").read()
if MARK in s:
    print("MIB-NB: ya corregido")
elif s.count(OLD) == 1 and s.count(ANCHOR) == 1:
    s = s.replace(OLD, NEW).replace(ANCHOR, FUNC + "\n" + ANCHOR)
    open(MIB, "w", encoding="latin-1").write(s)
    print("MIB-NB: eutra-CRS-SequenceInfo calculado (25 PRB, PRB 22 -> 26)")
else:
    sys.exit("no se encontró el fragmento esperado en asn1_msg_NB_IoT.c (¿cambió el commit de OAI?)")
