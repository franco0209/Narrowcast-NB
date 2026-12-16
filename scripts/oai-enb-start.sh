#!/usr/bin/env bash
# Arranque del eNB NB-IoT dentro del contenedor: genera la config desde el plan RF y lanza lte-softmodem.
# El plan lo valida el panel/rf-check.sh ANTES de encender el contenedor; aqui solo se traduce.
set -euo pipefail
PLAN="${RF_PLAN:-/data/rf-plan.yaml}"
TMPL=/config/enb.nbiot.conf.tmpl
OUT=/tmp/enb.nbiot.conf
# valor de una clave del plan, sin comillas ni comentario final ("clave: valor   # comentario")
get() { sed -n "s/^$1:[[:space:]]*\"\{0,1\}\([^\"#]*\)\"\{0,1\}[[:space:]]*\(#.*\)\{0,1\}\$/\1/p" "$PLAN" 2>/dev/null | sed 's/[[:space:]]*$//' | head -n1; }

if [ "${S1_ONLY:-0}" = 1 ]; then
  # Desactivado: lte-softmodem abre el USRP si lo encuentra y EMITIRIA (antes decia "no emite", y no era cierto
  # con un USRP accesible). Para probar S1 sin radio, usar el Laboratorio (oai-lab, radio falsa).
  echo "ERROR: S1_ONLY esta desactivado por seguridad (emitiria con un USRP conectado). Usa el Laboratorio (oai-lab)."; exit 1
else
  [ -f "$PLAN" ] || { echo "ERROR: no hay plan RF ($PLAN)"; exit 1; }
  BAND=$(get band); DL_HZ=$(get dl_freq_hz); TXG=$(get tx_gain)
  [ -n "$BAND" ] && [ -n "$DL_HZ" ] && [ -n "$TXG" ] || { echo "ERROR: plan RF incompleto (band, dl_freq_hz, tx_gain)"; exit 1; }
fi
case "$BAND" in   # offset UL-DL (Hz) de las bandas permitidas
  3) UL_OFFSET=-95000000;; 8) UL_OFFSET=-45000000;; 20) UL_OFFSET=41000000;; 28) UL_OFFSET=-55000000;;
  *) echo "ERROR: banda $BAND no permitida"; exit 1;;
esac
# En esta rama de OAI "tx_gain" del .conf se pasa tal cual a UHD set_tx_gain(): es GANANCIA en dB (no atenuacion).
# Cadena: enb_config.c -> lte-softmodem.c (openair0_cfg.tx_gain) -> usrp_lib.cpp. Se usa el valor del plan sin convertir.
# La potencia real depende del modelo de USRP: medirla con analizador de espectro antes de usar antena.
# Red PLMN (debe coincidir con la SIM) y ancho de la portadora LTE que aloja el NB-IoT, desde el plan RF.
MCC=$(get mcc); MNC=$(get mnc); NRB=$(get n_rb_dl)
MCC=${MCC:-001}; MNC=${MNC:-01}; NRB=${NRB:-25}
if [[ ${CAMPO_FIX21:-0} == 1 ]]; then
  [[ "$BAND:$DL_HZ:$(get ul_freq_hz):$(get earfcn):$TXG:$NRB:$MCC:$MNC:$(get duracion_max_s)" == 8:930000000:885000000:3500:0:25:999:70:120 ]] ||
    { echo "Plan incompatible con la plantilla fija del X300"; exit 1; }
  DL_HZ=929992500
fi
# La capa física de OAI pone el ancla NB-IoT en el PRB 22, fijo. Solo con 25 PRB cae en la rejilla de 100 kHz
# (anclas válidas con 25 PRB: 2, 7, 17 y 22). Con 50 PRB queda a 50 kHz de la rejilla y ningún módulo encuentra la celda.
case "$NRB" in 25) ;; *) echo "ERROR: n_rb_dl debe ser 25 (5 MHz): con $NRB PRB el ancla NB-IoT de OAI (PRB 22) queda fuera de la rejilla de 100 kHz"; exit 1;; esac
if [[ ${1:-} == --validar-plan ]]; then exit 0; fi
sed -e "s/@BAND@/$BAND/" -e "s/@DL_HZ@/$DL_HZ/" -e "s/@UL_OFFSET@/$UL_OFFSET/" -e "s/@TX_GAIN@/$TXG/" \
    -e "s/@MCC@/$MCC/" -e "s/@MNC@/$MNC/" -e "s/@N_RB_DL@/$NRB/" \
    -e "s/@MME_IP@/${MME_IP:-10.44.0.10}/" -e "s#@ENB_IP@#${ENB_IP:-10.44.0.40}#g" "$TMPL" > "$OUT"
echo "eNB NB-IoT: banda $BAND, DL $DL_HZ Hz, UL offset $UL_OFFSET, ganancia TX $TXG dB, PLMN $MCC/$MNC, $NRB PRB, MME ${MME_IP:-10.44.0.10}"
exec stdbuf -oL -e0 /opt/oai/cmake_targets/lte_build_oai/build/lte-softmodem -O "$OUT" -S "$@"
