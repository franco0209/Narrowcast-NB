#!/usr/bin/env bash
# Comprobación previa de la prueba de campo. NO EMITE: el USRP solo se sondea y el módem pasa a modo avión
# (AT+CFUN=4, SIM activa y radio apagada) para leer la IMSI, y vuelve a AT+CFUN=0.
# Uso: scripts/campo/verificar.sh       Sale con el número de comprobaciones fallidas.
set -uo pipefail
case "${1:-}" in -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "$0"; exit 0;; esac
cd "$(dirname "$0")/../.."
PLAN=${RF_PLAN:-data/rf-plan.yaml}; IMG=${OAI_IMAGE:-narrowcast-nb/oai-nbiot:local}; ADDR=${USRP_ADDR:-192.168.10.2}
PORT=${MODEM_PORT:-/dev/ttyACM0}; MP=${MPREMOTE:-mpremote}; FAIL=0
ok()  { echo "PASS  $*"; }
bad() { echo "FAIL  $*"; FAIL=$((FAIL+1)); }
note(){ echo "NOTA  $*"; }
get() { sed -n "s/^$1:[[:space:]]*\"\{0,1\}\([^\"#]*\)\"\{0,1\}[[:space:]]*\(#.*\)\{0,1\}\$/\1/p" "$PLAN" 2>/dev/null | sed 's/[[:space:]]*$//' | head -n1; }

echo "== Equipo"
[ -d /proc/net/sctp ] && ok "SCTP disponible en el kernel" || bad "SCTP no cargado (sudo modprobe sctp)"
[ "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null)" = performance ] && ok "procesador en modo performance" || bad "procesador no está en performance (sudo scripts/campo/ajustes-host.sh)"
[ "$(sysctl -n net.core.wmem_max)" -ge 33554432 ] && ok "búfer de envío de red ≥ 32 MB" || bad "net.core.wmem_max pequeño (sudo scripts/campo/ajustes-host.sh)"
on=$(cat /sys/devices/system/cpu/cpu0/cpuidle/state1/disable 2>/dev/null || echo 0); [ "$on" = 1 ] && ok "estados de reposo profundos desactivados" || note "estados de reposo activos (OAI puede llegar tarde; sudo scripts/campo/ajustes-host.sh)"
systemctl is-active -q ModemManager && bad "ModemManager activo (ocupa el puerto del módulo: sudo systemctl stop ModemManager)" || ok "ModemManager detenido"

echo "== USRP ($ADDR)"
probe=$(docker run --rm --network host --entrypoint uhd_usrp_probe "$IMG" --args "addr=$ADDR" 2>&1)
if echo "$probe" | grep -q "compatibility number"; then bad "FPGA incompatible con el UHD de OAI: $(echo "$probe" | grep -o 'Expected FPGA compatibility number [0-9]*, but got [0-9]*') (ver docs/operacion/prueba-de-campo.md §2)"
elif echo "$probe" | grep -q "Mboard:"; then ok "USRP accesible desde OAI: $(echo "$probe" | grep -m1 'Mboard:' | sed 's/.*Mboard: //')"
else bad "USRP no responde en $ADDR"; fi

echo "== Plan RF ($PLAN)"
scripts/rf-check.sh >/tmp/rfcheck.$$ 2>&1 && ok "rf-check: se puede transmitir" || { bad "rf-check bloquea:"; grep FAIL /tmp/rfcheck.$$ | sed 's/^/        /'; }
rm -f /tmp/rfcheck.$$
MCC=$(get mcc); MNC=$(get mnc); NRB=$(get n_rb_dl); MCC=${MCC:-001}; MNC=${MNC:-01}; NRB=${NRB:-25}; echo "      red del plan: $MCC/$MNC, $NRB PRB"
[ "$NRB" = 25 ] && ok "25 PRB: el ancla NB-IoT de OAI (PRB 22) cae en la rejilla de 100 kHz" \
                || bad "n_rb_dl: $NRB; debe ser 25 (con otro ancho el ancla NB-IoT de OAI queda fuera de la rejilla)"

echo "== Módulo ($PORT)"
IMSI=""
if [ ! -e "$PORT" ]; then bad "módulo no conectado (¿cable de datos?)"
elif ! { [ -r "$PORT" ] && [ -w "$PORT" ]; }; then bad "sin permiso en $PORT (sudo setfacl -m u:\$USER:rw $PORT)"
else
  # El SIM7000G (firmware 1529B08) apaga también la SIM en modo avión (AT+CFUN=4): leer la IMSI exigiría encender la
  # radio, así que aquí no se lee. Pásala con SIM_IMSI si quieres comprobar el HSS por IMSI exacta.
  r=$("$MP" connect "$PORT" exec "
import at
if not at.alive(): print('MUDO')
else: print(at.at('AT+CFUN?')); print(at.at('AT+CMNB?')); print(at.at('AT+CBANDCFG?'))" 2>&1)
  if echo "$r" | grep -q MUDO; then bad "el módem no responde (scripts/campo/modem.sh encender)"
  else
    ok "el módem responde"
    echo "$r" | grep -q '+CFUN: 0' && ok "radio del módem apagada (la sesión la enciende)" || note "radio del módem encendida (scripts/campo/modem.sh radio-off)"
    echo "$r" | grep -q '+CMNB: 2' && ok "módem solo en NB-IoT" || note "módem no está solo en NB-IoT (scripts/campo/modem.sh preparar)"
    echo "$r" | grep -q '"NB-IOT",8' && ok "NB-IoT en banda 8" || note "revisar bandas NB-IoT del módem"
  fi
fi
IMSI=${SIM_IMSI:-}
if [ -n "$IMSI" ]; then
  [ "${IMSI:0:$((3+${#MNC}))}" = "$MCC$MNC" ] && ok "la red del plan ($MCC/$MNC) coincide con la SIM (SIM_IMSI)" || bad "la SIM (SIM_IMSI) es de ${IMSI:0:3}/${IMSI:3:2}… y el plan dice $MCC/$MNC"
fi

echo "== Núcleo"
docker exec nb-mme grep -q "mcc: $MCC, mnc: $MNC" /etc/open5gs/mme.yaml 2>/dev/null && ok "MME con la red $MCC/$MNC" || bad "el MME no usa $MCC/$MNC (scripts/campo/preparar-red.sh y recrear mme)"
if [ -n "$IMSI" ]; then
  n=$(docker exec nb-mongo mongosh --quiet open5gs --eval "print(db.subscribers.countDocuments({imsi:'$IMSI'}))" 2>/dev/null)
  [ "$n" = 1 ] && ok "SIM dada de alta en el HSS" || bad "la SIM no está en el HSS (darla de alta en la WebUI con su K/OPc)"
else
  n=$(docker exec nb-mongo mongosh --quiet open5gs --eval "print(db.subscribers.countDocuments({imsi:/^$MCC$MNC/}))" 2>/dev/null)
  [ "${n:-0}" -ge 1 ] && ok "el HSS tiene $n abonado(s) de la red $MCC/$MNC" || bad "el HSS no tiene abonados de la red $MCC/$MNC (dar de alta la SIM)"
fi
docker inspect nb-enb-nbiot >/dev/null 2>&1 || bad "falta el contenedor nb-enb-nbiot (ver docs/operacion/prueba-de-campo.md §5)"
docker inspect nb-enb-nbiot --format '{{.HostConfig.CapAdd}}' 2>/dev/null | grep -q SYS_NICE && ok "eNB con SYS_NICE" || bad "eNB sin SYS_NICE (recrearlo con el compose.yaml actual)"
[ "$(docker inspect nb-enb-nbiot --format '{{.HostConfig.NetworkMode}}' 2>/dev/null)" = host ] && ok "eNB con la red del equipo (USRP por red)" || note "eNB en la red interna de Docker: bien para USRP USB; un X300 necesita compose.usrp-red.yaml"
echo; [ $FAIL -eq 0 ] && echo "TODO LISTO (no se ha emitido nada)" || echo "$FAIL comprobación(es) fallida(s) (no se ha emitido nada)"
exit $FAIL
