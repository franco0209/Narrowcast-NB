#!/usr/bin/env bash
# Sin argumentos valida Compose. Solo --emitir activa el módem y la radio.
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
export OAI_IMAGE=${FIX21_IMAGE:-narrowcast-nb/oai-nbiot:campo-8bb4c94}
export MPREMOTE=${MPREMOTE:-$HOME/.venv-esp/bin/mpremote}
export CAMPO_FIX21=1 RF_PLAN=data/rf-plan.yaml
dc=(docker compose -f compose.yaml -f compose.usrp-red.yaml -f compose.fix21.yaml)
mme_tag=campo-cp1
if [[ ${NB_CP2:-0} == 1 ]]; then
  dc+=(-f compose.cp2.yaml)
  mme_tag=campo-cp2
elif [[ ${NB_UDP:-0} == 1 ]]; then
  echo "UDP requiere el perfil CP2"; exit 1
fi
case ${1:-} in
  "") "${dc[@]}" --profile radio config -q; echo "Compose válido"; exit ;;
  --nucleo)
    export RF_PLAN=config/oai/fix21.example.yaml
    scripts/oai-enb-start.sh --validar-plan
    scripts/campo/preparar-red.sh --nbiot
    if [[ ${NB_CP2:-0} == 1 ]] && [[ $(docker inspect -f "{{.State.Running}} {{.Config.Image}}" nb-pgwc nb-pcrf 2>/dev/null | grep -c "^true narrowcast-nb/open5gs:campo-f290f6a$") == 2 ]]; then
      "${dc[@]}" up -d --no-deps --no-build mme
    else
      "${dc[@]}" up -d --no-deps --no-build mme pgwc pcrf
    fi
    exit ;;
  --emitir) ;;
  *) echo "Uso: $0 [--nucleo|--emitir]"; exit 64 ;;
esac
scripts/oai-enb-start.sh --validar-plan
scripts/rf-check.sh
for item in mme:$mme_tag pgwc:campo-f290f6a pcrf:campo-f290f6a; do
  [[ $(docker inspect -f '{{.State.Running}} {{.Image}}' "nb-${item%:*}") == "true $(docker image inspect -f '{{.Id}}' "narrowcast-nb/open5gs:${item#*:}")" ]] ||
    { echo "Revisar $item con --nucleo"; exit 1; }
done
[[ $(docker inspect -f '{{.State.Running}}' nb-enb-nbiot 2>/dev/null || echo false) == false ]]
FIX21_RAM=$(mktemp -d /dev/shm/nb-campo.XXXXXXXX)
export FIX21_RAM
mkdir "$FIX21_RAM"/{iq,tmp}
echo "Directorio privado de la sesión en RAM: $FIX21_RAM"
"${dc[@]}" --profile radio create --force-recreate enb-nbiot
scripts/campo/barrido.sh
PORT=${MODEM_PORT:-/dev/ttyACM0}
MP=$MPREMOTE
restaurar() {
  sed -i 's/^portadora_libre:.*/portadora_libre: no/' "$RF_PLAN"
  timeout 25 scripts/campo/modem.sh radio-off
  timeout 15 scripts/campo/modem.sh at 'AT+NCELLLOCK=0'
}
trap restaurar EXIT
scripts/campo/modem.sh encender
"$MP" connect "$PORT" exec "
import at
for c in ('AT+NCELLLOCK=0', 'AT+CFUN=1,1'):
    print('>>', c, '|', at.at(c, 5000).replace('\r', ' ').replace('\n', ' '))
"
sleep 12
scripts/campo/modem.sh encender
scripts/campo/modem.sh preparar
"$MP" connect "$PORT" exec "
import at
for c in (
    'AT+CGDCONT=1,\"IP\",\"internet\"',
    'AT+CGDCONT=13,\"IP\",\"internet\"',
    'AT+CNBS=3',
    'AT+NCELLLOCK=1,3518,0',
    'AT+CENG=1,1',
    'AT+CNBS?',
    'AT+NCELLLOCK?',
    'AT+CGDCONT?',
    'AT+CFUN?',
):
    print('>>', c, '|', at.at(c, 3000).replace('\r', ' ').replace('\n', ' '))
"
listo=0
for intento in {1..20}; do
  if timeout 15 scripts/campo/modem.sh at AT | tail -1 | grep -q OK; then listo=$((listo+1)); else listo=0; fi
  if (( listo >= 3 )); then break; fi
  sleep 2
done
(( listo >= 3 )) || { echo "Módem sin respuesta estable"; exit 1; }
scripts/campo/verificar.sh
scripts/campo/sesion.sh "X300 SIM7000G fix21"
