# Prueba de campo: eNB OAI NB-IoT con USRP real y un módulo comercial

Cómo montar la prueba con radio real **en cualquier laptop**, paso a paso, y qué se ha conseguido hasta ahora. Las reglas de emisión están en [`seguridad-rf.md`](../rf-safety.md) y se aplican siempre: plan RF completo, autorización escrita, barrido el mismo día, ganancia mínima y corte automático.

## Estado (2026-12-10): todavía no hay registro por radio

| Pieza | Estado |
|---|---|
| Núcleo con el fork NB-IoT, SIM real dada de alta, red PLMN de la SIM | Listo |
| USRP X300 accesible desde OAI (FPGA para UHD 3.15) | Listo |
| Módulo LilyGO T-SIM7000G controlado por AT | Listo ([`firmware/t-sim7000g-micropython`](../../firmware/t-sim7000g-micropython/README.md)) |
| Procedimiento seguro de emisión (barrido, plan, corte, registro, vigía, apagado) | Listo ([`scripts/campo/`](../../scripts/campo)) |
| eNB OAI en el aire de forma estable | **Sí en la PC de laboratorio** (sesión 6: 300 s, 75 muestras tardías). En la laptop de pruebas (ThinkPad T470p, 4 CPU, Ethernet 1 GbE) OAI aborta a los pocos segundos |
| **El módulo encuentra la celda** | **Pendiente**: en la sesión 6 se quedó buscando (`+CEREG: 2,2`, `NO SERVICE`). Se corrigió el MIB-NB de OAI ([modificaciones §6.1](../oai-patches.md)); después se hallaron y corrigieron dos errores del SIB1-NB y el MIB-NB ([parches](../oai-patches.md)), **sin probar al aire** |

Once sesiones (930/885 MHz, banda 8, ganancia 0, barrido previo libre, registradas en `data/logs/rf-sessions.csv`):

| Sesión | Cambio | Resultado |
|---|---|---|
| 1 | — | OAI sale al fijar prioridades: faltaba `SYS_NICE` (corregido en `compose.yaml`) |
| 2 | 10 MHz, gobernador *powersave* | Muestras de TX tarde (`LLLL`), `got 6216 of 15360`, OAI sale |
| 3 | 10 MHz, gobernador *performance*, búferes de red 32 MB | `got 14808 of 15360`, OAI sale |
| 4 | **5 MHz** (`n_rb_dl: 25`) | `got 1560 of 7680`, OAI sale |
| 5 | 5 MHz y estados de reposo C1-C10 desactivados | `got 644 of 7680`, OAI sale |
| 6 | **PC de laboratorio**, 5 MHz, PLMN 999/70 de la SIM | OAI estable los 300 s; S1 Setup a los 3 s y el MME marca el eNB como NB-IoT; el módem no se registra (`NO SERVICE`): 15 sondeos con `+CEREG: 2,2` y `CSQ 99`, y **12 con `2,0` y `CSQ 24`** (midió señal; sin interpretar hasta ver el orden en `modem.log`). Después se intentó corregir el MIB-NB |
| 7 | Imagen con el parche del MIB-NB (sin efecto, ver abajo) | OAI sale a los 9 s (1438 muestras tardías, `got 3332 of 7680`); el módem no llegó a sondearse |
| 8 | Repetición | OAI aguanta 170 s y sale con el mismo error; el módem queda en `+CEREG: 2,0` y `CSQ 99` (no mide señal) |
| 9 | Ganancia TX 15 dB | OAI sale a los 11 s (1419 tardías) |
| 10 | Ganancia TX 15 dB | OAI sale a los 10 s (1828 tardías) |
| 11 | Imagen **anterior** al parche, ganancia 25 dB | OAI sale a los 84 s (4511 tardías): el parche no es la causa de las caídas; el módem sigue en `2,0`, `CSQ 99` |

**Corrección (2026-12-12):** en las sesiones 7 a 10 el parche del MIB-NB no tenía efecto y las 11 sesiones anunciaron banda 28 en el SIB1-NB. Ver [parches de OAI](../oai-patches.md).

Conclusiones y siguientes pasos: [`conclusiones-campo.md`](conclusiones-campo.md).

Comprobado en el código de OAI tras la sesión 8:
- la secuencia NPSS (`primary_synch_NB_IoT.h`) coincide con la Zadoff-Chu de raíz 5 y el código de cobertura de TS 36.211;
- se coloca en la subtrama 5, símbolos 3 a 13, PRB 22.

La siguiente comprobación es medir si de verdad sale señal por la antena del USRP y a qué frecuencia: se espera un bloque de unos 180 kHz alrededor de 931,8075 MHz.

Una captura **solo de recepción** a 7,68 MS/s durante 10 s no perdió ninguna muestra: el enlace con el X300 funciona. El fallo está en que OAI entrega tarde las muestras de transmisión desde la primera subtrama, en todas las configuraciones. El módem, con la radio encendida durante las sesiones, no llegó a ver la celda (`+CPSI: NO SERVICE`).

**Problemas conocidos de esta rama de OAI que afectan al campo:**
1. **Tiempo real**: lo de arriba. Lo siguiente a probar es un PC con más núcleos y 10 GbE hacia el X300, o un USRP B210 por USB (el que usaron los autores de la rama).
2. **Posición del canal NB-IoT fija en el código**: la capa física transmite el ancla en el PRB 22 (`RB_IoT_ID=22`). Con 25 PRB está en la rejilla; con 50 PRB no, por eso en campo solo se admiten 25. El MIB-NB anunciaba un `eutra-CRS-SequenceInfo` (8) que no correspondía a ese PRB: corregido el 2026-12-12, sin probar al aire ([modificaciones §6.1](../oai-patches.md)). Antes se interpretó el 8 como el PRB transmitido; era incorrecto.
3. **Sin paging**: el manejador S1AP de `Paging` está vacío (ver [`../laboratorio/pruebas-oai.md`](../docencia/laboratorio/pruebas-oai.md), hallazgo 4).

## Atajo
Todos los pasos de abajo están automatizados en [`scripts/campo/`](../../scripts/campo/README.md):

```bash
sudo scripts/campo/ajustes-host.sh
MPREMOTE=~/.venv-esp/bin/mpremote scripts/campo/prueba-completa.sh --nbiot --ensayo   # comprueba todo, no emite
MPREMOTE=~/.venv-esp/bin/mpremote scripts/campo/prueba-completa.sh --nbiot "descripción"
```

Lo que sigue explica qué hace cada paso y lo que hay que preparar a mano una vez (USRP, SIM, plan RF).

## 1. Preparar la laptop (una vez)
Instalación normal del [README](../../README.md#install-step-by-step), y además:

```bash
sudo apt install python3-numpy        # el barrido analiza el espectro con numpy
sudo usermod -aG dialout $USER        # acceso al puerto del módulo (volver a iniciar sesión)
```

Antes de cada jornada de campo (se pierden al reiniciar):

```bash
sudo modprobe sctp
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
sudo sysctl -w net.core.wmem_max=33554432 net.core.rmem_max=33554432
for f in /sys/devices/system/cpu/cpu*/cpuidle/state[1-9]/disable; do echo 1 | sudo tee $f >/dev/null; done
sudo systemctl stop ModemManager      # ocupa /dev/ttyACM* si está activo
```

## 2. USRP X300: FPGA compatible con OAI (una vez por USRP)
La imagen de OAI usa **UHD 3.15** y exige el número de compatibilidad de FPGA **36**. Un X300 grabado para UHD 4.x (número 39) da `Expected FPGA compatibility number 36, but got 39`. Comprobar y, si hace falta, grabar (el X300 en `192.168.10.2`, la laptop en la misma red, por ejemplo `192.168.10.10`):

```bash
docker run --rm --network host --entrypoint uhd_usrp_probe narrowcast-nb/oai-nbiot:local --args addr=192.168.10.2 | grep -iE "error|Mboard"
mkdir -p ~/uhd315 && docker run --rm --network host -v ~/uhd315:/imgs --entrypoint uhd_images_downloader narrowcast-nb/oai-nbiot:local -t x300 -i /imgs
docker run --rm --network host -v ~/uhd315:/imgs --entrypoint uhd_image_loader narrowcast-nb/oai-nbiot:local \
  --args "type=x300,addr=192.168.10.2" --fpga-path /imgs/usrp_x300_fpga_HG.bit
```

Luego **apagar y encender el X300**. No desconectarlo durante la grabación (portátil enchufado). Para volver a UHD 4.x, repetir con las herramientas UHD del equipo. Mientras tenga la imagen de 3.15, el UHD 4.x del equipo no podrá usarlo.

## 3. SIM del módulo en el HSS
La celda y el núcleo deben usar la **red PLMN de la SIM** (los primeros dígitos de su IMSI: `AT+CIMI`). Dar de alta la SIM en la WebUI de Open5GS (<http://127.0.0.1:9999>) con su IMSI, K, OPc y AMF (vienen en la hoja del proveedor; no se pueden leer de la SIM). **Las claves no se guardan en Git.** Si el SQN del HSS va por detrás del de la SIM, el primer intento acaba en una resincronización automática: es normal.

## 4. Plan RF
`cp rf-plan.example.yaml data/rf-plan.yaml` y completarlo. Además de los campos de [`seguridad-rf.md`](../rf-safety.md):

```yaml
mcc: "999"          # red de la SIM
mnc: "70"
n_rb_dl: 25         # 25 (5 MHz) o 50 (10 MHz)
```

Elegir la frecuencia con un barrido de **solo recepción** del par bajada/subida (`dl_freq_hz` y `ul_freq_hz` del plan) y repetirlo con otras frecuencias si sale ocupado:

```bash
scripts/campo/barrido.sh     # 0 = libre; 3 = ocupado. Resultados en data/campo/barrido/barridos.txt
```

En la banda 8 del lugar de pruebas, el 2026-12-10, el único par libre fue **930 MHz de bajada / 885 MHz de subida** (EARFCN 3500). Las demás portadoras tenían señales de hasta +51 dB: si el receptor capta señales de fuera, el lugar **no está aislado**. Marcar `portadora_libre: sí` solo tras un barrido libre y comprobar con `scripts/rf-check.sh`.

## 5. Núcleo y eNB
```bash
scripts/campo/preparar-red.sh --nbiot      # MME con la PLMN del plan y las funciones NB-IoT del fork
docker compose -f compose.yaml -f data/campo/compose.campo.yaml up -d --no-deps --force-recreate mme
docker rm -f nb-enb-nbiot 2>/dev/null
docker compose --profile radio -f compose.yaml -f compose.usrp-red.yaml create enb-nbiot   # USRP por red (X300)
```

Sin `--nbiot` el MME se comporta como el Open5GS original (todas las funciones del fork apagadas). Con un USRP por USB (B210), crear el eNB sin `compose.usrp-red.yaml` y añadir el dispositivo USB como indica `compose.yaml`.

## 6. Módulo
Grabar MicroPython y `at.py` y dejar el módem en NB-IoT, banda 8 y radio apagada: [`firmware/t-sim7000g-micropython`](../../firmware/t-sim7000g-micropython/README.md). La sesión lo encuentra en `MODEM_PORT` (por defecto `/dev/ttyACM0`) con `mpremote` (`MPREMOTE=~/.venv-esp/bin/mpremote`).

## 7. Emitir
```bash
MPREMOTE=~/.venv-esp/bin/mpremote scripts/campo/sesion.sh "descripción de la prueba"
```

El script repite el barrido y aborta si no está libre; emite con `rf-run.sh` (corte a `duracion_max_s` y registro); enciende la radio del módem solo mientras el eNB está arriba; detiene el eNB si OAI aborta; y al salir deja el eNB parado y el módem con la radio apagada. Todo queda en `data/campo/sesion-*/`: `hitos.txt`, `enb.log`, `mme.log`, `modem.log` y `captura.pcap` (S1AP, S6a y S11).

**Nunca** uses `S1_ONLY=1` en el eNB real: con un USRP accesible emitiría en banda 3 (el script ahora lo rechaza).
