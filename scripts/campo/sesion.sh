#!/usr/bin/env bash
# Sesión de campo: eNB OAI NB-IoT con USRP real + módulo (opcional), con todas las barreras de seguridad.
#   1. barrido.sh justo antes (aborta si la portadora no está libre)
#   2. rf-run.sh: vuelve a validar el plan, corta a duracion_max_s y registra la sesión en data/logs/rf-sessions.csv
#   3. vigía: si OAI aborta (exit_fun) detiene el eNB en el acto (a veces el proceso queda colgado)
#   4. módem (si MODEM_PORT existe y hay mpremote): radio encendida solo mientras emite el eNB; estado cada ~5 s
#   5. al salir, pase lo que pase: eNB detenido, radio del módem apagada (AT+CFUN=0), captura S1AP cerrada
# Requisitos: contenedor nb-enb-nbiot creado (ver docs/campo.md §2.5), plan RF completo.
# Uso: scripts/campo/sesion.sh "descripción para el registro"
set -u
case "${1:-}" in -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "$0"; exit 0;; esac
cd "$(dirname "$0")/../.."
R=$PWD; DESC=${1:-"campo"}; PORT=${MODEM_PORT:-/dev/ttyACM0}; MP=${MPREMOTE:-$(command -v mpremote || true)}
umask 077
[[ "${RF_PLAN:-data/rf-plan.yaml}" -ef data/rf-plan.yaml ]] || { echo "Verifica data/rf-plan.yaml"; exit 1; }
mkdir -p data/campo || exit 1
L=$R/data/campo/sesion-$(date +%Y%m%d-%H%M%S); mkdir "$L" || exit 1; echo "Sesión: $L"
log() { echo "$(date -u +%T) $*" | tee -a "$L/hitos.txt"; }
informe() { scripts/campo/analizar.sh "$L" || echo "Análisis pendiente: $L"; }
trap informe EXIT
docker inspect nb-enb-nbiot >/dev/null 2>&1 || { echo "ERROR: falta el contenedor nb-enb-nbiot (créalo primero)"; exit 1; }
docker inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}' nb-enb-nbiot > "$L/revision.txt"
docker inspect -f '{{.Image}}' nb-enb-nbiot > "$L/imagen.txt"
scripts/campo/barrido.sh > "$L/barrido.txt" 2>&1 || { cat "$L/barrido.txt"; log "ABORTADO: la portadora no está libre (o falló el barrido)"; exit 3; }
log "barrido previo: $(head -1 "$L/barrido.txt")"
pl() { sed -n "s/^$1:[[:space:]]*\"\{0,1\}\([^\"#]*\)\"\{0,1\}[[:space:]]*\(#.*\)\{0,1\}\$/\1/p" data/rf-plan.yaml 2>/dev/null | sed 's/[[:space:]]*$//' | head -n1; }
log "parámetros: banda $(pl band), DL $(pl dl_freq_hz) Hz, UL $(pl ul_freq_hz) Hz, ganancia TX $(pl tx_gain) dB, $(pl n_rb_dl) PRB, red $(pl mcc)/$(pl mnc), imagen $(docker inspect -f '{{.Config.Image}}' nb-enb-nbiot 2>/dev/null || echo desconocida)"
# Contadores de la tarjeta de red hacia el USRP, antes y después: las pérdidas explican "got N of M" de OAI
NIC=$(ip route get "${USRP_ADDR:-192.168.10.2}" 2>/dev/null | sed -n 's/.* dev \([^ ]*\).*/\1/p' | head -1)
netstats() {
  [ -n "$NIC" ] || return
  for f in /sys/class/net/"$NIC"/statistics/{rx,tx}_{dropped,errors,missed_errors,fifo_errors}; do
    [ -r "$f" ] && echo "sys_${f##*/} $(cat "$f")"
  done
  ethtool -S "$NIC" 2>/dev/null | sed -n 's/^ *\([a-z_0-9]*\): \([0-9]*\)$/\1 \2/p'; }
netstats > "$L/red_antes.txt"; [ -n "$NIC" ] && echo "$NIC" > "$L/red_nic.txt"
modem() { [ -n "$MP" ] && [ -e "$PORT" ] && timeout 20 "$MP" connect "$PORT" exec "$1" 2>&1; }
N0=$(( $(docker logs nb-mme 2>&1 | wc -l) + 1 ))
cleanup() {
  local salida=$?
  trap - EXIT
  trap '' INT TERM HUP
  if [ -n "${RFPID:-}" ] && kill -0 "$RFPID" 2>/dev/null; then
    kill "$RFPID" 2>/dev/null
  fi
  if timeout 10 docker stop -t 3 nb-enb-nbiot >/dev/null 2>&1 &&
     [ "$(docker inspect -f '{{.State.Running}}' nb-enb-nbiot 2>/dev/null)" = false ]; then log "eNB detenido"
  else log "ALERTA: eNB, apagado sin confirmar"; salida=1; fi
  for pid in "${WATCH:-}" "${LIVE:-}" "${MPID:-}"; do
    if [ -n "$pid" ]; then kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null; fi
  done
  docker inspect -f 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} inicio={{.State.StartedAt}} fin={{.State.FinishedAt}}' nb-enb-nbiot > "$L/contenedor.txt"
  netstats > "$L/red_despues.txt"
  if [ -n "$MP" ] && [ -e "$PORT" ] || [ -n "${MPID:-}" ]; then
    if modem "import at; print(at.at('AT+CFUN=0',10000)); print(at.at('AT+CFUN?',2000))" > "$L/apagado.log" &&
        grep -q '+CFUN: 0' "$L/apagado.log"; then log "módem: radio apagada (CFUN=0)"
    else log "ALERTA: módem, apagado sin confirmar"; salida=1; fi
  fi
  if [[ -n ${receiver:-} ]]; then
    docker rm -f "$receiver" >/dev/null 2>&1
    if grep -q '^RECEIVED ' "$L/udp.log"; then log "UDP recibido en PGW-U"; else log "UDP sin recepción en PGW-U"; fi
  fi
  docker stop -t 2 nb-cap >/dev/null 2>&1
  docker logs nb-mme 2>&1 | tail -n +"$N0" | sed 's/\x1b\[[0-9;]*m//g' > "$L/mme.log"
  # El contenedor persiste entre sesiones. Descartar trazas de un arranque anterior.
  if [ "$(docker inspect -f '{{index .Config.Labels "narrowcast.trace"}}' nb-enb-nbiot 2>/dev/null)" = 1 ]; then
    if timeout 15 docker cp nb-enb-nbiot:/tmp/nb-trace.bin "$L/trace.tmp" &&
       [ "$L/trace.tmp" -nt "$L/imagen.txt" ]; then
      mv "$L/trace.tmp" "$L/nb-trace.bin"
    else
      log "Sin traza UHD reciente para esta sesión"
    fi
  fi
  informe
  exit "$salida"
}
trap cleanup EXIT
trap 'exit 130' INT TERM HUP
probe_code=""
if [[ ${NB_UDP:-0} == 1 ]]; then
  token="NB1-$(python3 -c 'import secrets; print(secrets.token_hex(8))')"
  [[ "$token" =~ ^NB1-[0-9a-f]{16}$ ]] || exit 1
  receiver="nb-probe-${token:4:8}"
  printf '%s\n' "$token" | docker run --rm -i --name "$receiver" --network container:nb-pgwu \
    --cap-drop ALL --read-only -v "$PWD/scripts/campo/udp-probe.py:/probe.py:ro" \
    --entrypoint python narrowcast-nb/app:campo-fix21 /probe.py > "$L/udp.log" 2>"$L/udp-error.log" &
  for _ in {1..50}; do
    grep -q '^READY$' "$L/udp.log" && break
    sleep .1
  done
  grep -q '^READY$' "$L/udp.log" || { log "ABORTADO: receptor UDP no disponible"; exit 1; }
  probe_code="token='$token'
$(cat scripts/campo/udp-sim7000.py)"
  log "Receptor UDP listo en PGW-U"
fi
docker rm -f nb-cap >/dev/null 2>&1
docker run -d --rm --name nb-cap --net container:nb-mme --cap-add NET_RAW -v "$L":/out --entrypoint tcpdump \
  "${OPEN5GS_IMAGE:-narrowcast-nb/open5gs:local}" -i any -U -s0 -w /out/captura.pcap 'sctp or port 2123' >/dev/null    # S1AP, S6a (Diameter sobre SCTP) y S11 (GTP-C)
DUR=$(sed -n 's/^duracion_max_s:[[:space:]]*\([0-9]*\).*/\1/p' data/rf-plan.yaml | head -1); DUR=${DUR:-120}
T0=$(date +%s); log "inicio de emisión (máximo $DUR s)"
scripts/rf-run.sh --resultado "$DESC" -- docker start -a nb-enb-nbiot > "$L/enb.log" 2>&1 &
RFPID=$!
python3 scripts/campo/diagnostico.py "$L" --vivo &
LIVE=$!
( while kill -0 $RFPID 2>/dev/null; do
    if (( $(date +%s) - T0 >= 10#$DUR + 2 )); then
      log "Límite excedido: solicitando parada del contenedor"
      docker stop -t 1 nb-enb-nbiot >/dev/null 2>&1
      break
    fi
    if grep -qa "exit_fun" "$L/enb.log" 2>/dev/null; then log "OAI abortó (exit_fun): eNB detenido por el vigía"; docker stop -t 2 nb-enb-nbiot >/dev/null 2>&1; break; fi
    sleep 1; done ) &
WATCH=$!
S1=0
for i in $(seq 1 150); do
  grep -qa "s1ap_eNB_handle_s1_setup_response" "$L/enb.log" && { S1=1; log "S1 Setup del eNB a los $(( $(date +%s)-T0 )) s"; break; }
  kill -0 $RFPID 2>/dev/null || { log "el eNB terminó antes del S1 Setup"; break; }
  sleep 1
done
REST=$(( 10#$DUR - ($(date +%s)-T0) - 15 ))
if [ "$S1" = 1 ] && [ -n "$MP" ] && [ -e "$PORT" ] && kill -0 $RFPID 2>/dev/null && [ $REST -gt 20 ]; then
  log "módem: solicitud de encendido, sondeo $REST s"
  if [[ ${CAMPO_FIX21:-0} == 1 ]]; then
    PYTHONUNBUFFERED=1 "$MP" connect "$PORT" exec "margen=$REST
token=None
$probe_code
$(cat scripts/campo/sondeo-fix21.py)" >> "$L/modem.log" 2>&1 &
  else
  PYTHONUNBUFFERED=1 "$MP" connect "$PORT" exec "
import at, time
print(at.at('AT+CFUN=1',8000)); time.sleep(2); print(at.at('AT+CEREG=2',2000)); print(at.at('AT+COPS=0',3000))
t=time.ticks_ms()
while time.ticks_diff(time.ticks_ms(),t) < $REST*1000:
    s=time.ticks_diff(time.ticks_ms(),t)//1000
    print(s, ' | '.join(at.at(c,2500).replace(chr(13),' ').replace(chr(10),' ') for c in ('AT+CEREG?','AT+CPSI?','AT+CSQ')))
    time.sleep(3)
" >> "$L/modem.log" 2>&1 &
  fi
  MPID=$!
elif [ ! -e "$PORT" ]; then log "módem no conectado ($PORT): la sesión sigue sin él"
else log "sin sondeo del módem (S1=$S1, margen restante=$REST s). Verificar mpremote y duración."; fi
wait "$RFPID"; rc=$?
log "rf-run terminó con código $rc"
if [ "$S1" = 1 ] && [ "$rc" = 124 ] && grep -aq "Sesión cortada por límite" "$L/enb.log" &&
   ! grep -aqE 'exit_fun|\[recv\] X300|Segmentation fault' "$L/enb.log"; then exit 0; fi
exit 1
