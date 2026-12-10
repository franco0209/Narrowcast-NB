#!/usr/bin/env bash
# Resumen de una sesión de campo: hitos, por qué terminó OAI, qué vio el módem, qué registró el MME y qué pidió
# el módulo en el Attach (decodificando la captura). Escribe resumen.md dentro de la sesión.
# Uso: scripts/campo/analizar.sh [data/campo/sesion-AAAAMMDD-HHMMSS]   (por defecto, la última)
set -uo pipefail
cd "$(dirname "$0")/../.."
S=${1:-$(ls -d data/campo/sesion-* 2>/dev/null | sort | tail -1)}
[ -d "$S" ] || { echo "No hay sesiones en data/campo/"; exit 1; }
PY=${CONF_PY:-conformance/.venv/bin/python}; [ -x "$PY" ] || PY=python3
{
echo "# Sesión $(basename "$S")"; echo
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
if [ -f "$S/captura.pcap" ] || [ -f "$S/s1ap.pcap" ]; then
  "$PY" scripts/campo/analizar_pcap.py "$( [ -f "$S/captura.pcap" ] && echo "$S/captura.pcap" || echo "$S/s1ap.pcap")" 2>&1 | grep -v "^CryptoMobile\|IMEISV, _from_char"
else echo "(sin captura)"; fi
echo '```'
} > "$S/resumen.md"
cat "$S/resumen.md"
