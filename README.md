# Narrowcast-NB

Soporte **NB-IoT para el núcleo Open5GS**, con su banco de pruebas, un laboratorio sin radio y pruebas de campo con USRP y un módulo comercial.

## Qué se hizo

| Pieza | Qué es | Estado | Dónde |
|---|---|---|---|
| **Fork de Open5GS** (MME y SMF) | NB-IoT: marca de eNB, tipo de acceso, timers NB-S1, PSM, eDRX y reglas asociadas (R1–R9) | Registro CP-CIoT probado con SIM7000G (R10). [Entrega UDP de 20 bytes por radio](docs/bitacoras/2026-12-16.md) | [`open5gs-nbiot`](https://github.com/franco0209/open5gs-nbiot) · [requisitos](docs/fork-open5gs/README.md) |
| **Fork de OAI** | `develop-nb-iot` con MIB/SIB1, NRS, fase in-band, acceso aleatorio y X300 corregidos (O1–O7) | Registro físico con fix21 en B8 | [`oai-nbiot`](https://github.com/franco0209/oai-nbiot) · [correcciones](docs/fork-oai/README.md) · [`docker/oai-nbiot/`](docker/oai-nbiot/README.md) |
| **Banco de pruebas** | eNB y UE emulados (S1AP y NAS con pycrate); los mismos casos contra el Open5GS original y el fork | Funciona | [`conformance/`](conformance/README.md) |
| **Laboratorio simulado** | eNB real de OAI con radio falsa, nodo de riego simulado y panel web | El nodo se registra y envía MQTT; no prueba la capa física | [`lab/oai-fakerf/`](lab/oai-fakerf/README.md) |
| **Pruebas de campo** | USRP X300 + módulo SIM7000G | [Seis registros el 16 de diciembre de 2026](docs/bitacoras/2026-12-16.md) | [`docs/campo.md`](docs/campo.md) |

Qué está verificado y con qué evidencia: [`CLAIMS.md`](CLAIMS.md).

<p align="center"><img src="docs/img/lab-network.png" alt="Laboratorio: nodo de riego, eNB de OAI y núcleo Open5GS con un paquete cruzando el plano de usuario" width="850"></p>

## Cómo encaja

```mermaid
flowchart LR
  PY["Banco: eNB/UE emulados"] -- S1AP --> MME
  LAB["Laboratorio: nodo simulado + OAI con radio falsa"] -- "S1AP / S1-U" --> MME
  HW["Campo: módulo + USRP + OAI"] -- "S1AP / S1-U" --> MME
  MME["Open5GS con el fork NB-IoT"] --> MQ["Mosquitto"] --> PANEL["Panel web"]
```

## Arrancar

Linux x86_64 con AVX2, 20 GB libres, Docker con Compose v2 y SCTP (probado en Ubuntu y WSL2).

```bash
git clone https://github.com/franco0209/Narrowcast-NB.git && cd Narrowcast-NB
cp .env.example .env            # cambia MQTT_PASS
mkdir -p data && sudo modprobe sctp
docker compose build mme webui app && docker compose up -d
docker build -t narrowcast-nb/oai-nbiot:local docker/oai-nbiot      # 20 min o más
scripts/campo/imagen.sh         # OAI del fork sobre :local; la usan el Laboratorio y el eNB de radio
```

Panel en <http://127.0.0.1:8080>, WebUI de Open5GS en <http://127.0.0.1:9999>. Nada emite radio.

## Licencias

Código propio: MIT. Open5GS y su fork son AGPL-3.0; OpenAirInterface y srsRAN conservan las suyas. Se usó IA (Claude) para escribir código y documentación. Para estudiar el proyecto: [`docs/docencia.md`](docs/docencia.md).
