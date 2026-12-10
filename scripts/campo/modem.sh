#!/usr/bin/env bash
# Control del módulo LilyGO T-SIM7000G (ESP32 + SIM7000G) con MicroPython y firmware/t-sim7000g-micropython/at.py.
# Uso: scripts/campo/modem.sh grabar | encender | info | preparar | radio-on | radio-off | at "AT+CMD"
# Variables: MODEM_PORT (por defecto /dev/ttyACM0), MPREMOTE y ESPTOOL (por defecto, en el PATH),
#            MICROPYTHON_BIN (firmware de MicroPython para ESP32; solo para "grabar").
set -uo pipefail
cd "$(dirname "$0")/../.."
PORT=${MODEM_PORT:-/dev/ttyACM0}; MP=${MPREMOTE:-mpremote}; ET=${ESPTOOL:-esptool}
[ -e "$PORT" ] || { echo "ERROR: no existe $PORT (¿cable de datos? ver firmware/t-sim7000g-micropython/README.md)"; exit 1; }
[ -r "$PORT" ] && [ -w "$PORT" ] || { echo "ERROR: sin permiso en $PORT: sudo setfacl -m u:\$USER:rw $PORT"; exit 1; }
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
  info)      cmds "['ATI','AT+CGMR','AT+CPIN?','AT+CIMI','AT+CFUN?','AT+CNMP?','AT+CMNB?','AT+CBANDCFG?','AT+CPSMS?','AT+CEREG?','AT+CPSI?','AT+CSQ']" \
               | sed -E 's/([0-9]{6})[0-9]{6,}/\1xxxxxxxxx/' ;;     # enmascara IMSI/IMEI
  preparar)  cmds "['AT+CFUN=0','AT+CMNB=2','AT+CNMP=38','AT+CBANDCFG=\"NB-IOT\",8','AT+CMNB?','AT+CBANDCFG?','AT+CFUN?']" ;;
  radio-on)  cmds "['AT+CFUN=1','AT+CEREG=2','AT+COPS=0']" ;;
  radio-off) cmds "['AT+CFUN=0','AT+CFUN?']" ;;
  at)        shift; cmds "['$*']" ;;
  *) echo "Uso: $0 grabar|encender|info|preparar|radio-on|radio-off|at \"AT+CMD\""; exit 1 ;;
esac
