#!/usr/bin/env bash
# Sesión de campo: eNB OAI NB-IoT con USRP real + módulo (opcional), con todas las barreras de seguridad.
#   1. barrido.sh justo antes (aborta si la portadora no está libre)
#   2. rf-run.sh: vuelve a validar el plan, corta a duracion_max_s y registra la sesión en data/logs/rf-sessions.csv
#   3. vigía: si OAI aborta (exit_fun) detiene el eNB en el acto (a veces el proceso queda colgado)
#   4. módem (si MODEM_PORT existe y hay mpremote): radio encendida solo mientras emite el eNB; estado cada ~5 s
#   5. al salir, pase lo que pase: eNB detenido, radio del módem apagada (AT+CFUN=0), captura S1AP cerrada
# Requisitos: contenedor nb-enb-nbiot creado (ver docs/operacion/prueba-de-campo.md), plan RF completo.
# Uso: scripts/campo/sesion.sh "descripción para el registro"
set -u
case "${1:-}" in -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "$0"; exit 0;; esac
cd "$(dirname "$0")/../.."
R=$PWD; DESC=${1:-"campo"}; PORT=${MODEM_PORT:-/dev/ttyACM0}; MP=${MPREMOTE:-$(command -v mpremote || true)}
L=$R/data/campo/sesion-$(date +%Y%m%d-%H%M%S); mkdir -p "$L"; echo "Sesión: $L"
log() { echo "$(date -u +%T) $*" | tee -a "$L/hitos.txt"; }
docker inspect nb-enb-nbiot >/dev/null 2>&1 || { echo "ERROR: falta el contenedor nb-enb-nbiot (créalo primero)"; exit 1; }
scripts/campo/barrido.sh > "$L/barrido.txt" 2>&1 || { cat "$L/barrido.txt"; log "ABORTADO: la portadora no está libre (o falló el barrido)"; exit 3; }
log "barrido previo: $(head -1 "$L/barrido.txt")"
pl() { sed -n "s/^$1:[[:space:]]*\"\{0,1\}\([^\"#]*\)\"\{0,1\}[[:space:]]*\(#.*\)\{0,1\}\$/\1/p" data/rf-plan.yaml 2>/dev/null | sed 's/[[:space:]]*$//' | head -n1; }
log "parámetros: banda $(pl band), DL $(pl dl_freq_hz) Hz, UL $(pl ul_freq_hz) Hz, ganancia TX $(pl tx_gain) dB, $(pl n_rb_dl) PRB, red $(pl mcc)/$(pl mnc), imagen ${OAI_IMAGE:-narrowcast-nb/oai-nbiot:local}"
# Contadores de la tarjeta de red hacia el USRP, antes y después: las pérdidas explican "got N of M" de OAI
NIC=$(ip route get "${USRP_ADDR:-192.168.10.2}" 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p' | head -1)
netstats() { [ -n "$NIC" ] && ethtool -S "$NIC" 2>/dev/null | sed -n 's/^ *\([a-z_0-9]*\): \([0-9]*\)$/\1 \2/p'; }
netstats > "$L/red_antes.txt"; [ -n "$NIC" ] && echo "$NIC" > "$L/red_nic.txt"
modem() { [ -n "$MP" ] && [ -e "$PORT" ] && "$MP" connect "$PORT" exec "$1" 2>&1; }
cleanup() {
  docker stop -t 3 nb-enb-nbiot >/dev/null 2>&1; log "eNB detenido"
  netstats > "$L/red_despues.txt"
  [ -n "${MPID:-}" ] && kill "$MPID" 2>/dev/null
  modem "import at; print(at.at('AT+CFUN=0',6000))" >> "$L/modem.log" && log "módem: radio apagada (CFUN=0)"
  docker stop -t 2 nb-cap >/dev/null 2>&1
  docker logs nb-mme 2>&1 | tail -n +"$N0" | sed 's/\x1b\[[0-9;]*m//g' > "$L/mme.log"
}
trap cleanup EXIT
docker rm -f nb-cap >/dev/null 2>&1
docker run -d --rm --name nb-cap --net container:nb-mme --cap-add NET_RAW -v "$L":/out --entrypoint tcpdump \
  "${OPEN5GS_IMAGE:-narrowcast-nb/open5gs:local}" -i any -U -s0 -w /out/captura.pcap 'sctp or port 2123' >/dev/null    # S1AP, S6a (Diameter sobre SCTP) y S11 (GTP-C)
N0=$(( $(docker logs nb-mme 2>&1 | wc -l) + 1 ))
DUR=$(sed -n 's/^duracion_max_s:[[:space:]]*\([0-9]*\).*/\1/p' data/rf-plan.yaml | head -1); DUR=${DUR:-120}
T0=$(date +%s); log "inicio de emisión (máximo $DUR s)"
scripts/rf-run.sh --resultado "$DESC" -- docker start -a nb-enb-nbiot > "$L/enb.log" 2>&1 &
RFPID=$!
( while kill -0 $RFPID 2>/dev/null; do
    if grep -qa "exit_fun" "$L/enb.log" 2>/dev/null; then log "OAI abortó (exit_fun): eNB detenido por el vigía"; docker stop -t 2 nb-enb-nbiot >/dev/null 2>&1; break; fi
    sleep 1; done ) &
for i in $(seq 1 150); do
  docker logs nb-mme 2>&1 | tail -n +"$N0" | grep -q "eNB-S1 accepted" && { log "S1 Setup del eNB a los $(( $(date +%s)-T0 )) s"; break; }
  kill -0 $RFPID 2>/dev/null || { log "el eNB terminó antes del S1 Setup"; break; }
  sleep 1
done
REST=$(( DUR - ($(date +%s)-T0) - 15 ))
if [ -n "$MP" ] && [ -e "$PORT" ] && kill -0 $RFPID 2>/dev/null && [ $REST -gt 20 ]; then
  log "módem: radio encendida, sondeo $REST s"
  "$MP" connect "$PORT" exec "
import at, time
print(at.at('AT+CFUN=1',8000)); time.sleep(2); print(at.at('AT+CEREG=2',2000)); print(at.at('AT+COPS=0',3000))
t=time.ticks_ms()
while time.ticks_diff(time.ticks_ms(),t) < $REST*1000:
    s=time.ticks_diff(time.ticks_ms(),t)//1000
    print(s, ' | '.join(at.at(c,2500).replace(chr(13),' ').replace(chr(10),' ') for c in ('AT+CEREG?','AT+CPSI?','AT+CSQ')))
    time.sleep(3)
" >> "$L/modem.log" 2>&1 &
  MPID=$!
elif [ ! -e "$PORT" ]; then log "módem no conectado ($PORT): la sesión sigue sin él"; fi
wait $RFPID; log "rf-run terminó con código $?"
