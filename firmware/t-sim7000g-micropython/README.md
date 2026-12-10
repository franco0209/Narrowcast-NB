# T-SIM7000G con MicroPython: hablar con el módem por comandos AT

Placa **LilyGO T-SIM7000G**: un ESP32 y un módem **SIMCom SIM7000G** (LTE-M / NB-IoT). El USB de la placa va a un
chip USB-serie (WCH CH9102, `1a86:55d4`) conectado al **ESP32**, no al módem. Para mandar comandos AT al módem hace
falta un programa en el ESP32 que haga de puente: aquí, MicroPython y `at.py`.

> Grabar MicroPython **borra** el programa que tenga el ESP32.

## 1. Que el equipo vea la placa
- Cable USB **de datos** (muchos solo cargan: es la causa más común de que no aparezca). Debe aparecer `/dev/ttyACM0`
  (`dmesg` o `journalctl -k` muestran `cdc_acm … ttyACM0`).
- Permiso: `sudo usermod -aG dialout $USER` (y volver a iniciar sesión), o temporal: `sudo setfacl -m u:$USER:rw /dev/ttyACM0`.
- **ModemManager** prueba los puertos `/dev/ttyACM*` y puede ocuparlos: `sudo systemctl stop ModemManager` durante las pruebas.

## 2. Grabar MicroPython y `at.py`
```bash
python3 -m venv ~/.venv-esp && ~/.venv-esp/bin/pip install esptool mpremote
curl -LO https://micropython.org/resources/firmware/ESP32_GENERIC-20260824-v1.29.0.bin   # probado con 1.29.0
~/.venv-esp/bin/esptool --port /dev/ttyACM0 erase-flash
~/.venv-esp/bin/esptool --port /dev/ttyACM0 --baud 460800 write-flash 0x1000 ESP32_GENERIC-20260824-v1.29.0.bin
~/.venv-esp/bin/mpremote connect /dev/ttyACM0 fs cp firmware/t-sim7000g-micropython/at.py :at.py
```

## 3. Encender el módem y consultarlo
```bash
M=~/.venv-esp/bin/mpremote
$M connect /dev/ttyACM0 exec "import at; print('ya encendido' if at.alive() else (at.pulse(1,1200) or 'pulso enviado'))"   # el pulso en GPIO 4 lo enciende
$M connect /dev/ttyACM0 exec "import at; [print(c, at.at(c)) for c in ('ATI','AT+CGMR','AT+CPIN?','AT+CIMI','AT+CBANDCFG?')]"
```
Si `alive()` devuelve `False` tras el pulso, espera unos 10 s y repite (`at.alive()`); no repitas el pulso con el
módem encendido: un segundo pulso lo **apaga**.

## 4. Configuración para la prueba de campo (solo NB-IoT, banda 8, radio apagada hasta tener la celda)
```bash
$M connect /dev/ttyACM0 exec "import at; [print(c, at.at(c,6000)) for c in ('AT+CFUN=0','AT+CMNB=2','AT+CNMP=38','AT+CBANDCFG=\"NB-IOT\",8')]"
```
`scripts/campo/sesion.sh` enciende la radio (`AT+CFUN=1`) solo mientras emite el eNB y la apaga al terminar.

Comandos útiles: `AT+CEREG?` (registro), `AT+CPSI?` (celda y señal), `AT+CSQ`, `AT+CPSMS?` (PSM), `AT+CFUN?`.
Medido con el firmware `1529B08SIM7000G`: `AT+CEDRXS?` responde `ERROR`.
