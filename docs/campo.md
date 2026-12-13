# Pruebas de campo: eNB OAI con USRP y un módulo NB-IoT

**Todavía no hay registro por radio.** Scripts y su uso: [`scripts/campo/`](../scripts/campo/README.md).

## 1. Reglas de emisión

Transmitir en banda celular sin permiso es ilegal y puede interferir a operadores. La radio nace apagada.

| Regla (`rf-check.sh` y el panel) | Valor |
|---|---|
| Bandas | B3, B8, B20, B28 |
| Ganancia TX | ≤ 30 dB, empezando en 0 |
| Modo cable | atenuación ≥ 60 dB |
| Modo antena | solo con permiso escrito (`antena_autorizada: sí`) |
| Duración | 1 a 600 s, con corte automático |
| Portadora | libre tras un barrido el mismo día |
| Autorización | `autorizado_por` con nombre y fecha |

Cada sesión queda en `data/logs/rf-sessions.csv`. No se mide potencia: eso requiere un analizador de espectro. El panel monta el socket de Docker (acceso de administrador): no lo expongas a la red.

## 2. Preparar el equipo (una vez)

### 2.1 Software
Instala según el [README](../README.md#arrancar) y además:
```bash
sudo apt install python3-numpy python3-venv
sudo usermod -aG dialout $USER                      # cierra sesión y vuelve a entrar
python3 -m venv ~/.venv-esp && ~/.venv-esp/bin/pip install esptool mpremote
echo 'export MPREMOTE=~/.venv-esp/bin/mpremote' >> ~/.bashrc
cd conformance && python3 -m venv .venv && .venv/bin/pip install -r requirements.freeze.txt && cd ..
```

### 2.2 Módulo LilyGO T-SIM7000G
Usa un cable USB de datos; antena en el conector LTE/MAIN.
```bash
sudo systemctl stop ModemManager
sudo setfacl -m u:$USER:rw /dev/ttyACM0             # se pierde al reconectar el USB
scripts/campo/modem.sh encender                     # "módem responde: True"
scripts/campo/modem.sh info                         # "SIM7000G R1529" y "+CPIN: READY"
scripts/campo/modem.sh preparar                     # solo NB-IoT, banda 8, radio apagada
```
El módem se apaga cada vez que la placa pierde corriente. Para un módulo nuevo: [firmware](../firmware/t-sim7000g-micropython/README.md).

### 2.3 USRP X300
Cable al puerto 0 (1 GbE), antena en TX/RX de la tarjeta A. Cambia `enp109s0` por tu tarjeta (`ip -br link`).
```bash
nmcli con add type ethernet ifname enp109s0 con-name usrp ipv4.method manual ipv4.addresses 192.168.10.10/24 ipv6.method ignore
nmcli con up usrp && ping -c 2 192.168.10.2
docker run --rm --network host --entrypoint uhd_usrp_probe narrowcast-nb/oai-nbiot:local --args addr=192.168.10.2 | grep -iE "error|Mboard"
```
Si dice `Expected FPGA compatibility number 36, but got 39`, hay que grabar la FPGA de UHD 3.15 (no desconectar durante la grabación; luego apagar y encender el X300):
```bash
mkdir -p ~/uhd315 && docker run --rm --network host -v ~/uhd315:/imgs --entrypoint uhd_images_downloader narrowcast-nb/oai-nbiot:local -t x300 -i /imgs
docker run --rm --network host -v ~/uhd315:/imgs --entrypoint uhd_image_loader narrowcast-nb/oai-nbiot:local \
  --args "type=x300,addr=192.168.10.2" --fpga-path /imgs/usrp_x300_fpga_HG.bit
```

### 2.4 SIM en el HSS
Las claves no se guardan en git.
```bash
read -s -p "K: " K; echo; read -s -p "OPc: " OPC; echo
docker compose run --rm -e SUBSCRIBER_IMSI=<IMSI> -e SUBSCRIBER_KEY="$K" -e SUBSCRIBER_OPC="$OPC" \
  -e SUBSCRIBER_AMF=8000 -e SUBSCRIBER_SQN=000000000000 -e APN_INTERNET=internet subscriber-provisioner
unset K OPC
```

### 2.5 Plan de radio y eNB
`cp rf-plan.example.yaml data/rf-plan.yaml` y complétalo. El usado el 2026-12-10:
```yaml
band: 8
earfcn: 3500
dl_freq_hz: 930000000
ul_freq_hz: 885000000
tx_gain: 0
modo: antena
atenuacion_db: 60
duracion_max_s: 300
portadora_libre: no          # "sí" solo tras un barrido libre
antena_autorizada: sí        # solo con permiso escrito
autorizado_por: "<nombre>, <fecha>"
mcc: "999"                   # la red de la SIM (AT+CIMI)
mnc: "70"
n_rb_dl: 25                  # en campo solo 25
```
El contenedor `nb-enb-nbiot` lo crea `prueba-completa.sh`. A mano:
```bash
scripts/campo/preparar-red.sh --nbiot
docker compose -f compose.yaml -f data/campo/compose.campo.yaml up -d --no-deps --force-recreate mme
docker compose --profile radio -f compose.yaml -f compose.usrp-red.yaml create enb-nbiot
```

## 3. El día de la prueba

1. `sudo scripts/campo/ajustes-host.sh` (se pierde al reiniciar). No dejes nada más corriendo.
2. Reinicia el módulo y confirma que sin eNB **busca** (`+CEREG: 2,2`, `CSQ 99`). Si queda en `2,0`, no busca y la sesión no vale.
   ```bash
   scripts/campo/modem.sh at "AT+CFUN=1,1"; sleep 20
   scripts/campo/modem.sh radio-on; sleep 60; scripts/campo/modem.sh info; scripts/campo/modem.sh radio-off
   ```
3. `scripts/campo/barrido.sh` (solo recibe). Si está libre, pon `portadora_libre: sí`. En el lugar de pruebas el par libre fue 930/885 MHz.
4. `scripts/campo/prueba-completa.sh --nbiot --ensayo` debe terminar en «TODO LISTO».
5. `scripts/campo/prueba-completa.sh --nbiot "descripción"` y lee `data/campo/sesion-*/resumen.md`.

Nunca uses `S1_ONLY=1` en el eNB real.

## 4. Resultados (11 sesiones, 2026-12-10)

| Sesiones | Equipo | Resultado |
|---|---|---|
| 1–5 | Laptop de 4 CPU | OAI se cae en segundos (la 1 por falta de `SYS_NICE`, ya corregido) |
| 6 | PC de laboratorio | 300 s, 75 muestras tardías. Módulo sin registro: 15 sondeos `2,2`/`CSQ 99` y **12 `2,0`/`CSQ 24`** (midió señal; sin interpretar) |
| 7–10 | Ídem, parche MIB-NB sin efecto; 9 y 10 con ganancia 15 | Caídas a los 9, 170, 11 y 10 s; hasta 1828 muestras tardías |
| 11 | Ídem, imagen anterior, ganancia 25 | Caída a los 84 s, 4511 tardías: la imagen no es la causa de las caídas |

En todas, el MME marcó el eNB como NB-IoT. Las 11 anunciaron **banda 28** y un MIB-NB sin corregir ([parches](../docker/oai-nbiot/README.md)), así que no está demostrado que el módulo no pueda ver la celda.

## 5. Problemas abiertos y siguientes pasos

### 5.1 OAI se cae (`got N of 7680`)
Sin causa identificada. Hipótesis: la tarjeta Realtek RTL8168h (anillos de 256, no ampliables) o la planificación del sistema. Para comprobar la tarjeta:
```bash
ethtool -S enp109s0 | grep -iE "drop|miss|err|fifo" > /tmp/antes.txt
# … sesión …
ethtool -S enp109s0 | grep -iE "drop|miss|err|fifo" | diff /tmp/antes.txt -
```

### 5.2 Medir el espectro
Nunca se midió. Con otro receptor deben verse unos 180 kHz en **931,8075 MHz** (PRB 22 de 25), con la NPSS cada 10 ms. OAI no transmite el resto de la portadora LTE. Si no se ve nada, revisa puerto y potencia; si aparece y desaparece, ataca 5.1.

### 5.3 Mejoras sin cambiar de tarjeta
En orden de esfuerzo: `ethtool --set-eee enp109s0 eee off` y apagar el Wi-Fi; kernel `lowlatency`; aislar núcleos para OAI; USRP B210 por USB; bajar la tasa de muestras modificando OAI.

## 6. Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `modem.sh info` vacío | Módem apagado: `modem.sh encender`; si no, reconecta el USB y repite `setfacl` |
| `ping 192.168.10.2` sin respuesta | Tarjeta sin IP, cable en el puerto 1 (`192.168.20.2`) o X300 arrancando |
| `rf-check bloquea` | El mensaje dice qué falta en el plan |
| La red del plan no coincide con la SIM | Corrige `mcc`/`mnc` |
| `ModuleNotFoundError: pycrate_asn1dir` | Falta el entorno de `conformance/` (2.1) |
