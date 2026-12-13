#!/usr/bin/env bash
# Prueba de campo completa, en orden: red PLMN del plan en el MME, eNB, módem, comprobación previa, sesión de
# emisión, resumen y restauración del lab.
# Uso: scripts/campo/prueba-completa.sh [--nbiot] [--ensayo] [--sin-restaurar] ["descripción"]
#   --nbiot          activa las funciones NB-IoT del fork en el MME (marca del eNB de OAI, PSM, eDRX, S1-U data)
#   --ensayo         prepara y comprueba todo, pero NO emite (se detiene antes de la sesión)
#   --sin-restaurar  deja el MME con la configuración de campo al terminar
# Variables: USRP_RED=0 si el USRP es USB (B210); MPREMOTE, MODEM_PORT, USRP_ADDR (ver verificar.sh y modem.sh).
set -uo pipefail
case "${1:-}" in -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "$0"; exit 0;; esac
cd "$(dirname "$0")/../.."
NBIOT=""; ENSAYO=0; RESTAURAR=1; DESC="campo: prueba completa"
for a in "$@"; do case "$a" in --nbiot) NBIOT=--nbiot;; --ensayo) ENSAYO=1;; --sin-restaurar) RESTAURAR=0;; -*) echo "Opción desconocida: $a. Operación cancelada."; exit 64;; *) DESC="$a";; esac; done
umask 077
mkdir -p data/campo || exit 1
PREVIO=data/campo/previo-$(date +%Y%m%d-%H%M%S)-$$.log
echo "Registro privado de preparación: $PREVIO"
exec > >(tee "$PREVIO") 2>&1
imagen_campo=$(scripts/campo/imagen.sh --nombre) || exit 1
export OAI_IMAGE=${OAI_IMAGE:-$imagen_campo}
if [ "$OAI_IMAGE" != "$imagen_campo" ]; then
  echo "AVISO: OAI_IMAGE selecciona $OAI_IMAGE en lugar de la versión verificada $imagen_campo."
fi
docker image inspect "$OAI_IMAGE" >/dev/null || { echo "Falta $OAI_IMAGE. Ejecuta scripts/campo/imagen.sh"; exit 1; }
paso() { echo; echo "=== $*"; }
PLAN=${RF_PLAN:-data/rf-plan.yaml}
pl() { sed -n "s/^$1:[[:space:]]*\"\{0,1\}\([^\"#]*\)\"\{0,1\}[[:space:]]*\(#.*\)\{0,1\}\$/\1/p" "$PLAN" 2>/dev/null | sed 's/[[:space:]]*$//' | head -n1; }
[[ "$PLAN" -ef data/rf-plan.yaml ]] || { echo "El eNB monta data/rf-plan.yaml. Usa ese mismo plan para toda la prueba."; exit 1; }
paso "Parámetros de esta ejecución"
echo "  modo:          $([ $ENSAYO = 1 ] && echo 'ENSAYO (no emite)' || echo 'EMISIÓN REAL')   funciones NB-IoT del fork: $([ -n "$NBIOT" ] && echo sí || echo no)"
echo "  descripción:   $DESC"
echo "  plan RF:       $PLAN: banda $(pl band), DL $(pl dl_freq_hz) Hz, UL $(pl ul_freq_hz) Hz, ganancia TX $(pl tx_gain) dB, modo $(pl modo), $(pl n_rb_dl) PRB"
echo "  red / límites: PLMN $(pl mcc)/$(pl mnc), duración máxima $(pl duracion_max_s) s, autorizado por: $(pl autorizado_por)"
echo "  equipos:       USRP ${USRP_ADDR:-192.168.10.2} (red=${USRP_RED:-1}), módem ${MODEM_PORT:-/dev/ttyACM0}, imagen OAI ${OAI_IMAGE:-narrowcast-nb/oai-nbiot:local}"
restaurar() {
  [ $RESTAURAR = 1 ] || return 0
  paso "Restaurar el MME del lab (configuración normal)"
  docker compose up -d --no-deps --force-recreate mme >/dev/null 2>&1 && echo "MME restaurado" || echo "ERROR: no se pudo restaurar el MME del lab"
}

paso "1. MME con la red del plan ${NBIOT:+y funciones NB-IoT}"
scripts/campo/preparar-red.sh $NBIOT || exit 1
docker compose -f compose.yaml -f data/campo/compose.campo.yaml up -d --no-deps --force-recreate mme >/dev/null || { echo "no se pudo recrear el MME"; exit 1; }
trap restaurar EXIT; sleep 5

paso "2. eNB (sin arrancarlo)"
docker rm -f nb-enb-nbiot >/dev/null 2>&1
if [ "${USRP_RED:-1}" = 1 ]; then docker compose --profile radio -f compose.yaml -f compose.usrp-red.yaml create enb-nbiot >/dev/null || exit 1
else docker compose --profile radio create enb-nbiot >/dev/null || exit 1; fi
docker inspect nb-enb-nbiot >/dev/null 2>&1 && echo "nb-enb-nbiot creado" || { echo "no se pudo crear el eNB"; exit 1; }

paso "3. Módem: encender y dejar en NB-IoT, banda 8, radio apagada"
if [ -e "${MODEM_PORT:-/dev/ttyACM0}" ]; then timeout 35 scripts/campo/modem.sh encender && timeout 45 scripts/campo/modem.sh preparar || { echo "Fallo de preparación del módem"; exit 2; }
else echo "módem no conectado: se comprobarán los demás componentes"; fi

paso "4. Comprobación previa (no emite)"
scripts/campo/verificar.sh; v=$?
if [ $v -ne 0 ]; then echo "Hay $v comprobación(es) fallida(s): corrígelas antes de emitir."; exit 2; fi
[ $ENSAYO = 1 ] && { echo; echo "ENSAYO: todo listo; no se emite."; exit 0; }

paso "5. Sesión de emisión (barrido previo, rf-run, vigía, comprobación de apagado)"
scripts/campo/sesion.sh "$DESC"
exit $?
