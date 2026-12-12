#!/usr/bin/env bash
# Control del módulo LilyGO T-SIM7000G (ESP32 + SIM7000G) con MicroPython y firmware/t-sim7000g-micropython/at.py.
# Uso: scripts/campo/modem.sh grabar | encender | info | preparar | radio-on | radio-off | at "AT+CMD" | interpretar
#   info         muestra los comandos AT clave y los explica en lenguaje llano (SIM, radio, registro, celda, señal)
#   interpretar  explica en lenguaje llano una salida de info recibida por la entrada estándar
# Variables: MODEM_PORT (por defecto /dev/ttyACM0), MPREMOTE y ESPTOOL (por defecto, en el PATH),
#            MICROPYTHON_BIN (firmware de MicroPython para ESP32; solo para "grabar").
set -uo pipefail
case "${1:-}" in -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "$0"; exit 0;; esac
cd "$(dirname "$0")/../.."
PORT=${MODEM_PORT:-/dev/ttyACM0}; MP=${MPREMOTE:-mpremote}; ET=${ESPTOOL:-esptool}
if [ "${1:-}" != interpretar ]; then    # "interpretar" solo lee texto de la entrada estándar y no necesita el módulo
  [ -e "$PORT" ] || { echo "ERROR: no existe $PORT (¿cable de datos? ver firmware/t-sim7000g-micropython/README.md)"; exit 1; }
  [ -r "$PORT" ] && [ -w "$PORT" ] || { echo "ERROR: sin permiso en $PORT: sudo setfacl -m u:\$USER:rw $PORT"; exit 1; }
fi
# Traduce la salida de "info" a lenguaje llano (lee de la entrada estándar).
interpretar() {
  local t; t=$(cat)
  local pin cfun cereg cpsi csq
  pin=$(echo "$t" | grep -o '+CPIN: [A-Z ]*' | head -1)
  cfun=$(echo "$t" | grep -o '+CFUN: [0-9]*' | head -1 | grep -o '[0-9]*$')
  cereg=$(echo "$t" | grep -o '+CEREG: [0-9]*,[0-9]*' | tail -1 | sed 's/.*,//')
  cpsi=$(echo "$t" | grep -o '+CPSI: [^|>]*' | tail -1 | sed 's/ OK.*//; s/ *$//')
  csq=$(echo "$t" | grep -o '+CSQ: [0-9]*' | tail -1 | grep -o '[0-9]*$')
  echo; echo "Interpretación:"
  case "$pin" in *READY*) echo "  SIM:        lista (+CPIN: READY)";; "") echo "  SIM:        sin dato (¿módem apagado? prueba: $0 encender)";; *) echo "  SIM:        $pin: la SIM no está lista";; esac
  case "$cfun" in 0) echo "  Radio:      apagada (CFUN=0); no busca red";; 1) echo "  Radio:      encendida (CFUN=1)";; 4) echo "  Radio:      modo avión (CFUN=4); en este firmware también apaga la SIM";; *) echo "  Radio:      sin dato";; esac
  case "$cereg" in
    0) echo "  Registro:   no registrado y sin buscar red (CEREG ...,0)";;
    1) echo "  Registro:   REGISTRADO en su red (CEREG ...,1)";;
    2) echo "  Registro:   buscando red (CEREG ...,2)";;
    3) echo "  Registro:   registro DENEGADO por la red (CEREG ...,3)";;
    4) echo "  Registro:   estado desconocido (CEREG ...,4)";;
    5) echo "  Registro:   REGISTRADO en roaming (CEREG ...,5)";;
    *) echo "  Registro:   sin dato";; esac
  case "$cpsi" in *"NO SERVICE"*) echo "  Celda:      sin servicio: no ha sincronizado con ninguna celda";; "") echo "  Celda:      sin dato";; *) echo "  Celda:      $cpsi";; esac
  if [ -z "$csq" ]; then echo "  Señal:      sin dato"; elif [ "$csq" = 99 ]; then echo "  Señal:      no medible (CSQ 99): no recibe ninguna celda"; else echo "  Señal:      CSQ $csq (0 a 31; más alto es mejor)"; fi
}
py() { "$MP" connect "$PORT" exec "$1"; }
cmds() { py "import at
for c in $1:
    print('>>', c, '|', at.at(c, 6000 if c.startswith('AT+CFUN=') else 2500).replace(chr(13),' ').replace(chr(10),' '))"; }
case "${1:-info}" in
  grabar)
    [ -n "${MICROPYTHON_BIN:-}" ] && [ -f "$MICROPYTHON_BIN" ] || { echo "Define MICROPYTHON_BIN=<ESP32_GENERIC-…bin>"; exit 1; }
    echo "AVISO: borra el programa actual del ESP32."; "$ET" --port "$PORT" erase-flash
    "$ET" --port "$PORT" --baud 460800 write-flash 0x1000 "$MICROPYTHON_BIN"; sleep 3
    "$MP" connect "$PORT" fs cp firmware/t-sim7000g-micropython/at.py :at.py ;;
  encender)  py "import at, time
if at.alive(): print('módem ya encendido')
else:
    at.pulse(1,1200); t=time.ticks_ms()
    while not at.alive() and time.ticks_diff(time.ticks_ms(),t) < 12000: time.sleep_ms(500)
    print('módem responde:', at.alive())" ;;
  info)      out=$(cmds "['ATI','AT+CGMR','AT+CPIN?','AT+CIMI','AT+CFUN?','AT+CNMP?','AT+CMNB?','AT+CBANDCFG?','AT+CPSMS?','AT+CEREG?','AT+CPSI?','AT+CSQ']")
             echo "$out" | sed -E 's/([0-9]{6})[0-9]{6,}/\1xxxxxxxxx/'      # enmascara IMSI/IMEI
             echo "$out" | interpretar ;;
  interpretar) interpretar ;;
  preparar)  cmds "['AT+CFUN=0','AT+CMNB=2','AT+CNMP=38','AT+CBANDCFG=\"NB-IOT\",8','AT+CMNB?','AT+CBANDCFG?','AT+CFUN?']" ;;
  radio-on)  cmds "['AT+CFUN=1','AT+CEREG=2','AT+COPS=0']" ;;
  radio-off) cmds "['AT+CFUN=0','AT+CFUN?']" ;;
  at)        shift; cmds "['$*']" ;;
  *) echo "Uso: $0 grabar|encender|info|preparar|radio-on|radio-off|at \"AT+CMD\""; exit 1 ;;
esac
