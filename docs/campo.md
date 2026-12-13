# Pruebas de campo: eNB OAI con USRP y un módulo NB-IoT

**Todavía no hay registro por radio.** Scripts y su uso: [`scripts/campo/`](../scripts/campo/README.md).

**¿Vas a campo? Sigue el §3 en orden.**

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

## 3. El día de la prueba (seguir en orden)

**Lleva:** autorización vigente para emitir, USRP X300 con antena, módulo con cable USB de datos y, si hay, otro receptor (RTL-SDR, HackRF o analizador). Todos los comandos van desde `~/Documentos/Narrowcast-NB`. **Si un paso no da lo esperado, no sigas:** mira §6 y anota la salida.

### Paso 1. Guardar lo de las sesiones anteriores
```bash
cd ~/Documentos/Narrowcast-NB
grep -E "^[0-9]+ " data/campo/sesion-20261210-161005/modem.log > ~/sesion6-modem.txt
LC_ALL=C lscpu > ~/cpu.txt
```

### Paso 2. Actualizar (necesita internet, no descarga nada de GitLab)
```bash
git checkout main && git pull --prune
F=/opt/oai/openair2/RRC/LITE/MESSAGES/asn1_msg_NB_IoT.c
G=/opt/oai/openair1/PHY/LTE_TRANSPORT/dlsch_modulation_NB_IoT.c
tiene() { docker run --rm --entrypoint grep narrowcast-nb/oai-nbiot:local -q "$1" "$2"; }
if tiene BAND_NB_IoT $F && tiene Narrowcast-NB $G; then
  echo "la imagen ya tiene los parches"
else
  docker tag narrowcast-nb/oai-nbiot:local narrowcast-nb/oai-nbiot:respaldo
  docker build -t narrowcast-nb/oai-nbiot:local -f - docker/oai-nbiot <<'EOF'
FROM narrowcast-nb/oai-nbiot:local
COPY patch-nbiot-sib1.py patch-nbiot-nrs.py /tmp/
RUN (grep -q BAND_NB_IoT /opt/oai/openair2/RRC/LITE/MESSAGES/asn1_msg_NB_IoT.c || python3 /tmp/patch-nbiot-sib1.py) && python3 /tmp/patch-nbiot-nrs.py && cd cmake_targets/lte_build_oai/build && make -j4 lte-softmodem > /tmp/make.log 2>&1 || { tail -n 30 /tmp/make.log; exit 1; }
EOF
fi
tiene BAND_NB_IoT $F && tiene Narrowcast-NB $G && echo "PARCHES OK"
docker compose --profile radio rm -f enb-nbiot
```
Una vez, guarda una copia de la imagen (la rama de OAI puede desaparecer de GitLab):
```bash
docker save narrowcast-nb/oai-nbiot:local | gzip > ~/oai-nbiot-parcheada.tar.gz
```

### Paso 3. Preparar la PC y el USRP
Antena del USRP en **TX/RX de la tarjeta A**, cable al puerto 0. **Reinicia la PC** con el X300 **apagado** y no abras nada más.
```bash
cd ~/Documentos/Narrowcast-NB
export MPREMOTE=~/.venv-esp/bin/mpremote
sudo scripts/campo/ajustes-host.sh          # termina en "OK: equipo listo"
docker compose up -d
lab/oai-fakerf/tiempo-real.sh               # 5 min, sin USRP y sin emitir
```
Guarda la salida del último comando: `tx_tarde` y `rx_atraso_5ms` deberían quedar en 0; si no, hay un problema de tiempo en la PC.

Ahora enciende el X300 y espera 40 s:
```bash
nmcli con up usrp; ping -c 2 192.168.10.2   # responde (si no existe el perfil: §2.3)
```

### Paso 4. Módulo: comprobar que busca **sin** eNB
```bash
scripts/campo/modem.sh encender             # "módem responde: True"
scripts/campo/modem.sh at "AT+CFUN=1,1"; sleep 20
scripts/campo/modem.sh radio-on; sleep 60; scripts/campo/modem.sh info; scripts/campo/modem.sh radio-off
```
**Esperado:** `+CPIN: READY`, `+CEREG: 2,2` y `+CSQ: 99,99`.
- Si sale `2,0`: no está buscando. Quita USB y batería, vuelve a conectar, repite `setfacl` (§2.2) y este paso.
- Si `CSQ` no es 99: hay otra celda cerca. Anótalo y sigue.

### Paso 5. Plan de radio y barrido
Revisa `autorizado_por` (nombre y fecha de hoy) en `data/rf-plan.yaml`.
```bash
sed -i 's/^tx_gain:.*/tx_gain: 0/; s/^portadora_libre:.*/portadora_libre: no/' data/rf-plan.yaml
scripts/campo/barrido.sh                    # debe decir LIBRE
sed -i 's/^portadora_libre:.*/portadora_libre: sí/' data/rf-plan.yaml    # solo si dijo LIBRE
scripts/campo/prueba-completa.sh --nbiot --ensayo      # "TODO LISTO", no emite
```

### Paso 6. Sesión (emite, 300 s)
```bash
scripts/campo/prueba-completa.sh --nbiot "parche SIB1 y MIB, ganancia 0"
```
Mientras emite, con el otro receptor busca **931,8075 MHz** (§5.2) y toma una foto de la pantalla.

Repite el paso 6 **tres veces** con los mismos ajustes, haya caída o no. No cambies la ganancia entre ellas: si cambias dos cosas a la vez no se sabrá cuál influyó.

### Paso 7. Recoger todo
```bash
grep -aE "ERROR_CODE|got [0-9]+ from USRP" data/campo/sesion-*/enb.log | sort | uniq -c > ~/caidas.txt
cat $(ls -d data/campo/sesion-* | tail -1)/resumen.md
tar czf ~/campo-$(date +%F).tar.gz data/campo -C ~ caidas.txt sesion6-modem.txt cpu.txt
```
Trae `~/campo-<fecha>.tar.gz` y las fotos del espectro. Contiene el IMSI de la SIM: no lo publiques.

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
