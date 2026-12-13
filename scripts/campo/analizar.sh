#!/usr/bin/env bash
# Genera el diagnóstico breve y el resumen privado de una sesión, incluso si quedó incompleta.
# Uso: scripts/campo/analizar.sh [data/campo/sesion-AAAAMMDD-HHMMSS]
set -uo pipefail
case "${1:-}" in -h|--help) sed -n '2,3p' "$0"; exit 0;; esac
cd "$(dirname "$0")/../.."
S=${1:-$(ls -d data/campo/sesion-* 2>/dev/null | sort | tail -1)}
[ -d "$S" ] || { echo "No hay sesiones en data/campo/"; exit 1; }
umask 077
PY=${CONF_PY:-conformance/.venv/bin/python}; [ -x "$PY" ] || PY=python3
PCAP="$S/captura.pcap"; [ -f "$PCAP" ] || PCAP="$S/s1ap.pcap"
if [ -s "$PCAP" ]; then
  timeout 20 "$PY" scripts/campo/analizar_pcap.py "$PCAP" > "$S/s1ap.txt" 2>&1 ||
    echo "ERROR al decodificar la captura. Verificar pycrate y el archivo." >> "$S/s1ap.txt"
else
  echo "(sin captura)" > "$S/s1ap.txt"
fi
python3 scripts/campo/diagnostico.py "$S" || exit 1
{
  echo "# Sesión $(basename "$S")"
  echo '~~~'; cat "$S/diagnostico.txt"; echo '~~~'
  echo "## Hitos"; echo '~~~'; cat "$S/hitos.txt" 2>/dev/null; echo '~~~'
  echo "## eNB (OAI)"; echo '~~~'
  grep -anE 'eNB NB-IoT:|Actual (TX|RX) (frequency|sample rate|gain)|exit_fun|rx_rf:|Error setting|\[recv\]|ERROR_CODE|[Aa]ssert|Segmentation fault' "$S/enb.log" 2>/dev/null | tail -40
  echo '~~~'
  echo "## Módem"; echo '~~~'
  grep -aE '^[0-9]+ ' "$S/modem.log" 2>/dev/null | cut -d' ' -f2- | sort | uniq -c
  echo '~~~'
  echo "## MME"; echo '~~~'
  grep -aEi 'eNB-S1 accepted|InitialUEMessage|Attach (request|complete|reject)|Authentication|Tracking area|NB-IoT|marked|Detach' "$S/mme.log" 2>/dev/null | cut -c1-160
  echo '~~~'
  echo "## Captura (S1AP y NAS)"; echo '~~~'; cat "$S/s1ap.txt"; echo '~~~'
} > "$S/resumen.md"
echo "Para soporte: $S/diagnostico.txt"
echo "Detalle privado: $S/resumen.md"
