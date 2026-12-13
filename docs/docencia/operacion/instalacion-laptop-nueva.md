# Instalación en una laptop o PC nueva (laboratorio y prueba de campo)

Guía lineal, de un equipo sin nada a una sesión con el USRP y el módulo. Cada paso termina con una comprobación. Para el detalle de cada pieza: [`prueba-de-campo.md`](../../operacion/prueba-de-campo.md) y [`scripts/campo/README.md`](../../../scripts/campo/README.md). Reglas de emisión: [`seguridad-rf.md`](../../rf-safety.md). Resultados obtenidos: [`conclusiones-campo.md`](../../operacion/conclusiones-campo.md).

**Qué se instala:** el núcleo Open5GS con el fork NB-IoT (se compila desde `github.com/franco0209/open5gs-nbiot`), el eNB OAI, el panel y los scripts de campo. **Qué no está en el repositorio:** las claves de la SIM (K y OPc) y el plan de radio (`data/rf-plan.yaml`).

## Parte A. Laboratorio (sin radio)

### A1. Requisitos
- Ubuntu en x86_64, **20 GB libres** (solo OAI ocupa unos 8,5 GB) y conexión a internet.
- Git y Docker con Compose v2: https://docs.docker.com/engine/install/ubuntu/

```bash
sudo usermod -aG docker $USER          # cierra sesión y vuelve a entrar
docker ps                              # sin "permission denied"
grep -c avx2 /proc/cpuinfo             # mayor que 0
df -h /                                # al menos 20 GB libres
```

### A2. Descargar y configurar
```bash
git clone https://github.com/franco0209/Narrowcast-NB.git
cd Narrowcast-NB
# Mientras no esté integrada en main, las correcciones de OAI están en una rama:
git checkout fix/oai-sib1-banda
cp .env.example .env                   # edita .env: cambia MQTT_PASS
mkdir -p data
sudo modprobe sctp
```

### A3. Construir y arrancar
```bash
docker compose build mme webui app     # compila el fork de Open5GS; tarda
docker compose up -d
docker compose ps                      # todo "running" (subscriber-provisioner termina solo)
docker build -t narrowcast-nb/oai-nbiot:local docker/oai-nbiot     # 20 min o más
```
Comprobación de OAI (el parche del MIB-NB debe estar en la imagen; debe dar 2):
```bash
docker run --rm --entrypoint grep narrowcast-nb/oai-nbiot:local -c "Narrowcast-NB" /opt/oai/openair2/RRC/LITE/MESSAGES/asn1_msg_NB_IoT.c
```

El panel queda en http://127.0.0.1:8080 y la WebUI de Open5GS en http://127.0.0.1:9999.

### A4. Preparar el eNB del laboratorio (una vez)
```bash
docker compose --profile oailab create oai-lab
docker start nb-oai-lab
until grep -q "eNB arrancando" data/oai-lab/oai.log 2>/dev/null; do sleep 5; done; echo listo
docker stop nb-oai-lab
```
Comprobación: en el panel, **Laboratorio** → **Preparar** → **Registrar nodo**. En unos 45 s el nodo queda registrado con una IP `10.58.x.x`.

## Parte B. Preparar la prueba de campo

### B1. Herramientas del equipo
```bash
sudo apt install -y python3-numpy python3-venv
sudo usermod -aG dialout $USER         # cierra sesión y vuelve a entrar
python3 -m venv ~/.venv-esp && ~/.venv-esp/bin/pip install esptool mpremote
echo 'export MPREMOTE=~/.venv-esp/bin/mpremote' >> ~/.bashrc && source ~/.bashrc
# Análisis de las capturas (pycrate):
cd conformance && python3 -m venv .venv && .venv/bin/pip install -r requirements.freeze.txt && cd ..
```

### B2. El módulo LilyGO T-SIM7000G
Ya trae MicroPython y `at.py` grabados; solo si es un módulo nuevo hay que grabarlo (`scripts/campo/modem.sh grabar`, ver [`firmware/t-sim7000g-micropython`](../../../firmware/t-sim7000g-micropython/README.md)).

1. Conecta el módulo con un **cable USB de datos** (muchos cables son solo de carga). Debe aparecer `/dev/ttyACM0`.
2. Libera el puerto y da permiso (el permiso se pierde al reconectar el USB):
   ```bash
   sudo systemctl stop ModemManager
   sudo setfacl -m u:$USER:rw /dev/ttyACM0
   ```
3. **Enciende el módem.** El ESP32 responde, pero el SIM7000G se apaga cada vez que la placa pierde corriente. Si tiene batería, comprueba que esté puesta:
   ```bash
   scripts/campo/modem.sh encender      # "módem responde: True"
   scripts/campo/modem.sh info          # debe incluir "SIM7000G R1529" y "+CPIN: READY"
   scripts/campo/modem.sh preparar      # solo NB-IoT, banda 8, radio apagada
   ```
   Si `info` no imprime nada, el módem está apagado: repite `encender`. Si sigue igual, desconecta y reconecta el USB y repite el `setfacl`.

La antena del módulo va en el conector **LTE/MAIN** (no en el de GPS).

### B3. USRP X300
El X300 debe tener el FPGA para UHD 3.15 (compatibilidad 36). Si ya lo tiene, **no lo regrabes**. Si no, ver [`prueba-de-campo.md`](../../operacion/prueba-de-campo.md) §2.

1. Conecta el cable al **puerto 0** del X300 (1 GbE, IP `192.168.10.2`). Espera 30 a 40 s tras encenderlo.
2. Dale IP fija a la tarjeta conectada (busca su nombre con `ip -br link`; aquí `enp109s0`):
   ```bash
   nmcli con add type ethernet ifname enp109s0 con-name usrp ipv4.method manual ipv4.addresses 192.168.10.10/24 ipv6.method ignore
   nmcli con up usrp
   ping -c 2 192.168.10.2
   ```
3. Comprobación del FPGA (no debe decir "Expected FPGA compatibility"):
   ```bash
   docker run --rm --network host --entrypoint uhd_usrp_probe narrowcast-nb/oai-nbiot:local --args addr=192.168.10.2 | grep -iE "error|Mboard"
   ```

La antena del USRP va en el puerto **TX/RX de la tarjeta A**.

### B4. Dar de alta la SIM en el HSS
Se puede hacer sin la interfaz web con el script del repositorio. Las claves **no se guardan en el repositorio**; léelas sin que queden en el historial:
```bash
read -s -p "K: " K; echo; read -s -p "OPc: " OPC; echo
docker compose run --rm \
  -e SUBSCRIBER_IMSI=<IMSI de la SIM> -e SUBSCRIBER_KEY="$K" -e SUBSCRIBER_OPC="$OPC" \
  -e SUBSCRIBER_AMF=8000 -e SUBSCRIBER_SQN=000000000000 -e APN_INTERNET=internet \
  subscriber-provisioner
unset K OPC
```
Debe responder `status: 'ok'`. El alta es idempotente (si el IMSI ya existe, lo actualiza). Si no coincide el SQN de la SIM, el primer attach hace una resincronización automática.

### B5. Plan de radio
```bash
cp rf-plan.example.yaml data/rf-plan.yaml
```
Edita `data/rf-plan.yaml`. El de las pruebas de 2026-12-10 era:
```yaml
band: 8
earfcn: 3500
dl_freq_hz: 930000000
ul_freq_hz: 885000000
tx_gain: 0
modo: antena
atenuacion_db: 60
duracion_max_s: 300
portadora_libre: no          # se pone en "sí" solo tras un barrido libre (paso C2)
antena_autorizada: sí        # solo con permiso escrito
autorizado_por: "<nombre de quien autoriza>, <fecha>"
mcc: "999"                   # los 5-6 primeros dígitos del IMSI de la SIM
mnc: "70"
n_rb_dl: 25                  # en campo solo 25 (con 50 el ancla de OAI queda fuera de la rejilla)
```
La red (`mcc`/`mnc`) **debe coincidir con la SIM**. Mantén `tx_gain` en 0 y súbelo de a poco, según [`seguridad-rf.md`](../../rf-safety.md).

## Parte C. El día de la prueba

### C1. Ajustes del equipo (se pierden al reiniciar)
```bash
sudo scripts/campo/ajustes-host.sh
# Debe mostrar: Gobernador: performance | wmem_max: 33554432 | ModemManager: inactive
```

### C2. Barrido (solo recepción, no emite)
```bash
scripts/campo/barrido.sh
```
Si dice **LIBRE**: `sed -i 's/^portadora_libre: no/portadora_libre: sí/' data/rf-plan.yaml`. Si dice OCUPADO, elige otro par de frecuencias (la subida va 45 MHz por debajo de la bajada en banda 8) y repite.

### C3. Ensayo completo, sin emitir
```bash
scripts/campo/prueba-completa.sh --nbiot --ensayo
```
Debe terminar en **«TODO LISTO»**. Cada FAIL indica cómo corregirlo.

### C4. Sesión real
```bash
scripts/campo/prueba-completa.sh --nbiot "descripción de la prueba"
```
Esto repite el barrido, arranca el eNB con corte por tiempo, enciende la radio del módulo solo mientras el eNB está arriba, captura S1AP, S6a y S11, y al final deja todo apagado y restaura el MME del laboratorio.

### C5. Leer el resultado
```bash
cat data/campo/sesion-*/resumen.md | less
```
Fíjate en:
- si OAI se mantuvo en el aire o abortó (`exit_fun`, muestras tardías `L`);
- el estado del módulo: `+CEREG` pasa de `2,0`/`2,2` a `1` o `5` si registra, y `CSQ` deja de ser `99`;
- si llegó un **Attach Request** y qué capacidades pidió.

Para medir si la tarjeta de red pierde paquetes, compara los contadores antes y después de una sesión (cambia `enp109s0` por tu tarjeta):
```bash
ethtool -S enp109s0 | grep -iE "drop|miss|err|fifo" > /tmp/antes.txt
# … sesión …
ethtool -S enp109s0 | grep -iE "drop|miss|err|fifo" | diff /tmp/antes.txt -
```

## Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `modem.sh info` no imprime nada | El módem está apagado: `modem.sh encender`. Si no, reconecta el USB y repite `setfacl` |
| `ERROR: sin permiso en /dev/ttyACM0` | `sudo setfacl -m u:$USER:rw /dev/ttyACM0` (se pierde al reconectar) |
| `ping 192.168.10.2` sin respuesta | La tarjeta no tiene IP en esa red (B3), el cable está en el puerto 1 (IP `192.168.20.2`) o el X300 aún arranca |
| `rf-check bloquea` | Falta algo en `data/rf-plan.yaml`; el mensaje dice qué |
| `la red del plan` no coincide con la SIM | Corrige `mcc`/`mnc` del plan y repite C3 |
| OAI aborta con `got N of 7680` | Falta de muestras en el enlace con el X300: ver [`conclusiones-campo.md`](../../operacion/conclusiones-campo.md) §3.1 y §5.3 |
| `ModuleNotFoundError: pycrate_asn1dir` | Falta el entorno de `conformance/` (B1) |
| `docker compose build` falla | Pega el final del error; es la primera compilación desde el fork |
