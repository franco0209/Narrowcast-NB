#!/usr/bin/env bash
# Resumen de una sesión de campo: hitos, por qué terminó OAI, qué vio el módem, qué registró el MME y qué pidió
# el módulo en el Attach (decodificando la captura). Escribe resumen.md dentro de la sesión.
# Uso: scripts/campo/analizar.sh [data/campo/sesion-AAAAMMDD-HHMMSS]   (por defecto, la última)
set -uo pipefail
case "${1:-}" in -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "$0"; exit 0;; esac
cd "$(dirname "$0")/../.."
S=${1:-$(ls -d data/campo/sesion-* 2>/dev/null | sort | tail -1)}
[ -d "$S" ] || { echo "No hay sesiones en data/campo/"; exit 1; }
PY=${CONF_PY:-conformance/.venv/bin/python}; [ -x "$PY" ] || PY=python3

# ---- Datos para el veredicto -------------------------------------------------------------------------------------
H="$S/hitos.txt"; E="$S/enb.log"; M="$S/modem.log"
secs() { date -u -d "$1" +%s 2>/dev/null; }
hora() { grep -aE "$1" "$H" 2>/dev/null | head -1 | cut -d' ' -f1; }
T_INI=$(hora "inicio de emisi|inicio emision"); T_FIN=$(hora "OAI abort"); [ -z "$T_FIN" ] && T_FIN=$(hora "rf-run termin")
DUR=""; [ -n "$T_INI" ] && [ -n "$T_FIN" ] && DUR=$(( $(secs "$T_FIN") - $(secs "$T_INI") ))
ABORT=0; [ -f "$E" ] && grep -qa "exit_fun" "$E" && ABORT=1
LATE=0; [ -f "$E" ] && LATE=$(tr -d '\r\n' < "$E" | grep -aoE 'L+' | tr -d '\n' | wc -c)
GOT=$(tr -d '\r' < "$E" 2>/dev/null | grep -aoE "got [0-9]+ (of [0-9]+|from USRP)" | tail -1)
ASK=$(tr -d '\r' < "$E" 2>/dev/null | grep -aoE "Asked for [0-9]+ samples" | tail -1)
S1=$(grep -aoE "S1 Setup del eNB a los [0-9]+ s" "$H" 2>/dev/null | head -1)
NBMARK=0; grep -qa "marked NB-IoT" "$S/mme.log" 2>/dev/null && NBMARK=1
CER=$(grep -aoE "\+CEREG: [0-9]+,[0-9]+" "$M" 2>/dev/null | sed 's/.*,//' | sort -u | tr '\n' ' ')
CSQV=$(grep -aoE "\+CSQ: [0-9]+" "$M" 2>/dev/null | grep -o '[0-9]*$' | sort -un | tr '\n' ' ')
CPSI_OK=0; grep -aE "\+CPSI:" "$M" 2>/dev/null | grep -qv "NO SERVICE" && CPSI_OK=1
REG=0; echo " $CER" | grep -qE " (1|5) " && REG=1
SIGNAL=0; for v in $CSQV; do [ "$v" != 99 ] && SIGNAL=1; done
PCAP="$S/captura.pcap"; [ -f "$PCAP" ] || PCAP="$S/s1ap.pcap"
PCOUT=""; [ -f "$PCAP" ] && PCOUT=$("$PY" scripts/campo/analizar_pcap.py "$PCAP" 2>&1 | grep -v "^CryptoMobile\|IMEISV, _from_char")
ATTACH=0; echo "$PCOUT" | grep -qi "attach" && ATTACH=1
NETD=""
if [ -f "$S/red_antes.txt" ] && [ -f "$S/red_despues.txt" ]; then
  NETD=$(awk 'NR==FNR{a[$1]=$2;next} ($1 in a) && ($2-a[$1])>0 && $1 ~ /drop|miss|err|fifo|over|short|crc/ {printf "%s +%d  ", $1, $2-a[$1]}' "$S/red_antes.txt" "$S/red_despues.txt")
fi

{
echo "# Sesión $(basename "$S")"; echo
echo "## Veredicto"
if [ "$ABORT" = 1 ]; then
  echo "- **OAI: ABORTÓ**${DUR:+ a los $DUR s}. Muestras de TX tardías: $LATE.${GOT:+ Último error de recepción: «$ASK, $GOT».} Significa que el USRP entregó menos muestras de las pedidas: el enlace o el equipo no sostienen el tiempo real."
elif [ -n "$DUR" ]; then echo "- **OAI: se mantuvo en el aire** ${DUR} s (muestras de TX tardías: $LATE)."
else echo "- OAI: sin datos suficientes en hitos.txt."; fi
if [ -f "$S/red_antes.txt" ] && [ -s "$S/red_despues.txt" ]; then echo "- Tarjeta de red hacia el USRP ($(cat "$S/red_nic.txt" 2>/dev/null)): ${NETD:-sin pérdidas ni errores en los contadores}"
else echo "- Tarjeta de red hacia el USRP: no se midió en esta sesión (ethtool -S antes y después)."; fi
echo "- Núcleo: $( [ -n "$S1" ] && echo "$S1" || echo 'el eNB NO llegó a hacer S1 Setup' ); eNB $( [ $NBMARK = 1 ] && echo 'marcado como NB-IoT por el MME (fork activo)' || echo 'sin marca NB-IoT en el MME (¿falta --nbiot o el fork?)' )."
if [ -z "$CER" ]; then echo "- Módem: sin datos (no estaba conectado o no se sondeó)."
else
  echo "- Módem: estados de registro vistos: $CER ($( [ $REG = 1 ] && echo 'LLEGÓ A REGISTRARSE' || echo 'nunca se registró'; )); señal $( [ $SIGNAL = 1 ] && echo "medible (CSQ $CSQV)" || echo 'no medible (CSQ 99)' ); celda $( [ $CPSI_OK = 1 ] && echo 'detectada' || echo 'no detectada' )."
fi
if [ ! -f "$PCAP" ]; then echo "- Captura: no hay."
elif [ $ATTACH = 1 ]; then echo "- Captura: el módulo envió un Attach Request (ver abajo qué pidió)."
else echo "- Captura: no hubo Attach Request: el módulo no llegó a la red."; fi
echo -n "- **Siguiente paso:** "
if [ "$ABORT" = 1 ]; then echo "estabilizar OAI antes de interpretar el módem (docs/operacion/conclusiones-campo.md §3.1 y §5.3)."
elif [ $REG = 0 ] && [ $ATTACH = 0 ]; then echo "OAI estable pero el módulo no ve la celda: medir el espectro durante la sesión (conclusiones-campo.md §5.2)."
elif [ $ATTACH = 1 ]; then echo "revisar el Attach y la respuesta del MME en la captura y el log del MME."
else echo "revisar los datos de abajo."; fi
echo
echo "## Hitos"; echo '```'; cat "$S/hitos.txt" 2>/dev/null; echo '```'
echo "## eNB (OAI)"
if [ -f "$S/enb.log" ]; then
  tr -d '\r' < "$S/enb.log" | grep -aE "eNB NB-IoT:|Actual (TX|RX) (frequency|sample rate|gain)" | sed 's/^/- /'
  L=$(tr -d '\r\n' < "$S/enb.log" | grep -aoE 'L+' | tr -d '\n' | wc -c); echo "- muestras de TX tardías (L): $L"
  tr -d '\r' < "$S/enb.log" | grep -aE "exit_fun|rx_rf:|Error setting" | sort -u | sed 's/\x1b\[[0-9;]*m//g; s/^/- **/; s/$/**/'
fi
echo "## Módem (estados distintos observados)"
grep -E "^[0-9]+ " "$S/modem.log" 2>/dev/null | cut -d' ' -f2- | sed 's/  */ /g' | sort | uniq -c | sed 's/^/- /' || echo "- sin datos del módem"
echo "## MME"
grep -E "eNB-S1 accepted|InitialUEMessage|Attach request|Attach complete|Attach reject|Authentication|Tracking area|NB-IoT|marked|Detach" "$S/mme.log" 2>/dev/null | cut -c1-160 | sed 's/^/- /' || true
echo "## Captura (S1AP y NAS)"; echo '```'
if [ -f "$PCAP" ]; then echo "$PCOUT"; else echo "(sin captura)"; fi
echo '```'
} > "$S/resumen.md"
cat "$S/resumen.md"
