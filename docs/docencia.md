# Docencia: entender Narrowcast-NB

Resumen para estudiar el proyecto. No es evidencia: lo verificado está en [`CLAIMS.md`](../CLAIMS.md).

## Qué es
Una red celular privada para sensores: módulo NB-IoT con SIM → estación base propia (OpenAirInterface + USRP) → núcleo propio (Open5GS) → MQTT → panel. **No se programa un protocolo celular**: se integran, configuran, protegen y observan dos proyectos abiertos que ya lo implementan.

## NB-IoT en cinco ideas
1. Es LTE reducido: una portadora de 180 kHz que reutiliza gran parte de la red 4G.
2. Sacrifica velocidad a cambio de alcance.
3. Con señal débil repite cada transmisión (niveles de cobertura CE0, CE1, CE2): más alcance, más latencia y más consumo.
4. Duerme casi siempre (PSM, eDRX), así que una orden desde la red puede tardar.
5. Se autentica con una SIM, como un móvil.

## Cómo se registra un sensor
1. El módulo sincroniza con la estación base (NPSS, NSSS), lee la información de la celda y pide acceso.
2. Envía el *Attach Request*; el eNB lo reenvía al MME por S1AP.
3. El núcleo lanza un desafío con la clave K de la SIM (Milenage), que nunca viaja: se autentican mutuamente.
4. Se acuerdan los algoritmos de seguridad.
5. Se crea la sesión de datos y se asigna una IP (`10.58.0.0/16`).
6. El sensor publica por MQTT; los datos cruzan el túnel GTP-U hasta el broker.

Una SIM clonada o sin alta falla en el paso 3.

## Vocabulario
| Término | Significa |
|---|---|
| UE / eNB / EPC | Dispositivo / estación base 4G / núcleo 4G |
| MME, HSS | Señalización y movilidad / base de datos de SIM |
| SGW, PGW | Pasarelas de datos |
| NAS | Señalización entre dispositivo y MME; el eNB solo la transporta |
| S1-MME, S1-U | eNB ↔ núcleo: señalización (S1AP sobre SCTP 36412) y datos (GTP-U, UDP 2152) |
| Uu, RRC | Interfaz de radio y su control de conexión |
| PRB | Bloque de recursos de radio |
| IMSI, K, OPc | Identidad de la SIM y sus claves |
| PLMN, TAC | Identificadores de red y de zona |
| USRP, UHD | Radio definida por software y su controlador |

## Cómo se unen las piezas
No se enlaza código con OAI ni con Open5GS: se unen por configuración, red, base de datos y lectura de registros.

| Unión | Debe coincidir |
|---|---|
| YAML de Open5GS (`config/open5gs/`) y `.conf` de OAI (`config/oai/`, rellenado por `scripts/oai-enb-start.sh`) | PLMN, TAC e IP |
| Suscriptor en MongoDB (`provisioning/`, panel, WebUI) | K y OPc de la SIM |
| TUN `ogstun` con NAT en el PGW-U | Subred de los UE; requiere `NET_ADMIN` y `/dev/net/tun` |
| freeDiameter (reescrito al arrancar el contenedor) | IP de cada par |

**Open5GS** (C) usa un proceso por función de red, cada uno con un bucle de eventos y una cola. **OAI** (C) es un solo ejecutable con tareas que se comunican por mensajes (ITTI) e hilos de tiempo real para la capa física; transmite con marcas de tiempo, cada subtrama 4 ms después de la recibida.

**Un detalle de OAI:** `tx_gain` es una **ganancia** (más es más potencia) y pasa sin convertir a UHD. Una versión anterior calculaba `90 − tx_gain`, que habría emitido casi al máximo. La potencia real sigue sin medirse.

## Panel y laboratorio
El panel (FastAPI + React, `app/`) muestra la red, gestiona suscriptores, controla la radio con confirmación y corte por tiempo, y aloja el **Laboratorio**: un nodo de riego simulado sobre el eNB de OAI con radio falsa. Se registra, envía datos, y permite probar SIM clonada, intruso y baja. Las guías de la pestaña Ayuda están en [`guide/`](guide).

Los efectos de radio del laboratorio son un **modelo** (`app/simlab/radio.py`), no mediciones: pérdida con exponente 3, CE0 ≥ −105, CE1 ≥ −115 y CE2 ≥ −128 dBm con 1, 8 y 64 repeticiones. Admite un solo nodo por arranque de OAI (~45 s).

## Problemas frecuentes al instalar
| Síntoma | Solución |
|---|---|
| `permission denied` en Docker | `sudo usermod -aG docker $USER` y volver a entrar |
| `define MQTT_USER en .env` | `cp .env.example .env` |
| `pull access denied` para `narrowcast-nb/...` | Falta construir esa imagen |
| MME o eNB no conectan | `sudo modprobe sctp` |
| `port is already allocated` | Cambiar `APP_PORT`, `WEBUI_PORT`, `MQTT_PORT` o `LAB_PORT` en `.env` |
| «OAI apagado» en el panel | Normal hasta pulsar **Registrar nodo** |
| `nb-oai-lab` sale con código 139 | OAI se cayó; repetir el registro. Log: `data/oai-lab/oai.log` |
