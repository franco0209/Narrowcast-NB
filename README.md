# Narrowcast-NB

**A private NB-IoT cellular network built from open-source software and low-cost hardware, with an interactive laboratory to see how it works.** A sensor with an NB-IoT module attaches over radio to your own base station and your own core network, with no operator involved, and its data shows up in a web control panel. The same network also runs without any radio: a virtual node registers through the real eNB and core, and you can open every layer.

```
ESP32 ──UART (AT)── NB-IoT module ~~ radio ~~ USRP (eNB) ── Ethernet ── PC (Open5GS core) ── MQTT ── Web panel
```

NB-IoT is the 3GPP low-power wide-area technology made for sensors that run for years on a battery. This project stands up **every element of that chain** (device, base station, core network, message broker and operations UI), so you can see, measure and break a real cellular IoT network end to end: SIM authentication, IP assignment, data transport, power saving and safe radio operation.

> Most cellular IoT demos hide the network behind an operator. This one puts the whole network on your desk, shows what each part is doing, and is honest about what is real and what is simulated.

**Just want to run it? Go to [Install](#install-step-by-step). Something not working? [Troubleshooting](#troubleshooting).**

<p align="center">
  <img src="docs/img/lab-ue-isometrico.png" alt="Inside the UE: isometric scene with the ESP32, the SIM7080G module and sensors on a table, and the plant, pump and water tank on the floor" width="900"><br>
  <sub><b>Inside the UE:</b> an animated isometric bench: sensors you can move, a plant that wilts, a pump that waters it and data flowing to the NB-IoT module.</sub>
</p>

## Install (step by step)

Follow every step in order, from a terminal. **The OpenAirInterface image is not downloaded or built by `docker compose up`: step 4 is mandatory** for the laboratory. Guía en español: [`docs/operacion/puesta-en-marcha.md`](docs/operacion/puesta-en-marcha.md).

### Requirements

| Need | Detail |
|---|---|
| System | Linux on x86_64 (tested on Ubuntu). Windows, macOS and ARM boards have not been tested. |
| CPU | Intel or AMD with AVX2: `grep -c avx2 /proc/cpuinfo` must print more than 0. |
| Disk | **20 GB free** recommended. The OAI build alone takes about 8.5 GB. |
| Software | Git, Docker Engine and Docker Compose v2 ([install guide](https://docs.docker.com/engine/install/)). |
| Network | Internet access to Docker Hub, GitHub, gitlab.eurecom.fr and the Ubuntu repositories. |
| Time | Plan on about an hour the first time, mostly compiling. |

Docker must work without `sudo`. If `docker ps` says *permission denied*: `sudo usermod -aG docker $USER`, then log out and back in.

### 1. Download and configure

```bash
git clone https://github.com/franco0209/Narrowcast-NB.git
cd Narrowcast-NB
cp .env.example .env      # open .env and change MQTT_PASS
mkdir -p data             # create it yourself, so that Docker does not create it as root
sudo modprobe sctp        # the core and the eNB talk over SCTP
```

### 2. Build the core, the web console and the panel

```bash
docker compose build mme webui app
```

Name these three services: `mme` builds the image shared by the whole core, and `app` the one shared by the panel and the lab simulator.

**The core is built from the NB-IoT fork of Open5GS** ([`franco0209/open5gs-nbiot`](https://github.com/franco0209/open5gs-nbiot), Open5GS v2.7.5 + requirements R1-R9), pinned to an exact commit in `compose.yaml`. With its options off (the default `config/open5gs/mme.yaml`) it behaves like stock Open5GS; what each option does is in [`docs/fork-mme/`](docs/fork-mme/README.md). To build stock Open5GS instead, set `OPEN5GS_REPO` and `OPEN5GS_COMMIT` in `.env` (see `.env.example`).

### 3. Start them

```bash
docker compose up -d
docker compose ps         # every service "running"; subscriber-provisioner exits on its own, that is normal
```

The panel is at <http://127.0.0.1:8080> and the Open5GS WebUI at <http://127.0.0.1:9999>. Nothing transmits.

### 4. Build the eNB (OpenAirInterface)

```bash
docker build -t narrowcast-nb/oai-nbiot:local docker/oai-nbiot
```

About 20 minutes or more, depending on the PC. It must finish without errors.

### 5. Create and prepare the laboratory eNB (once)

```bash
docker compose --profile oailab create oai-lab
docker start nb-oai-lab
until grep -q "eNB arrancando" data/oai-lab/oai.log 2>/dev/null; do sleep 5; done; echo ready
docker stop nb-oai-lab
```

The first start compiles the test hooks (1 to 2 minutes). If `ready` does not appear after 5 minutes, press Ctrl+C and read `data/oai-lab/prepare.log`.

### 6. Try the laboratory

Open <http://127.0.0.1:8080>, go to **Laboratorio**, press **Preparar** and then **Registrar nodo**. It takes about 45 seconds and ends with the node registered and an IP `10.58.x.x`. **"OAI apagado" is normal before pressing the button**: the panel starts OAI itself.

If any step fails, go to [Troubleshooting](#troubleshooting).

### Everyday commands

```bash
docker compose up -d                                 # start again (no rebuild needed)
git pull && docker compose build app && docker compose up -d   # update the panel
docker compose ps                                    # state of the services
docker logs -f nb-mme                                # any nb-* container
docker compose exec app python fake_device.py esp32-sim   # synthetic telemetry
docker compose --profile sim up -d && scripts/validate.sh # virtual radio (builds srsRAN the first time)
docker compose down                                  # stop, keeping data
docker compose down -v                               # stop and DELETE the subscribers
```

To set everything up on a new machine, follow the step-by-step guide [`docs/operacion/instalacion-laptop-nueva.md`](docs/operacion/instalacion-laptop-nueva.md) (in Spanish). For real radio you also need a USRP, a module with a SIM and written authorisation: follow the field guide [`docs/operacion/prueba-de-campo.md`](docs/operacion/prueba-de-campo.md) (USRP X300 setup, SIM, spectrum sweep, safe transmission sessions; in Spanish) and the rules in [`docs/operacion/seguridad-rf.md`](docs/operacion/seguridad-rf.md). As of 2026-12-10 the OAI NB-IoT eNB does not yet stay on air with a real USRP: the guide states what was measured and what is missing.

### Conformance bench (optional)

[`conformance/`](conformance/README.md) runs the same S1AP/NAS test cases against stock Open5GS and the fork. It needs a stock image to compare with:

```bash
docker build -t narrowcast-nb/open5gs-upstream:local \
  --build-arg OPEN5GS_REPO=https://github.com/open5gs/open5gs.git \
  --build-arg OPEN5GS_COMMIT=7dfd9a39649700c24c22f1978ed7a35541a72cca docker/open5gs
```

## Troubleshooting

The panel and the laboratory are in Spanish, so on-screen messages are quoted exactly as they appear. Rows marked *(not reproduced)* are deduced from the code or configuration and have not been seen on a test machine.

### First checks

```bash
docker compose ps -a                       # which services are up
docker ps -a --filter name=nb-oai-lab      # the lab eNB is listed separately
docker images | grep narrowcast            # which images were built
df -h .                                    # free disk space
```

OAI does **not** write to `docker logs`. Its output is in `data/oai-lab/prepare.log` (first-time preparation) and `data/oai-lab/oai.log` (the running eNB).

### Installation and build

| Symptom | Cause | Fix |
|---|---|---|
| `permission denied` on the Docker socket | Your user is not in the `docker` group | `sudo usermod -aG docker $USER`, then log out and back in |
| `.env not found` or `define MQTT_USER en .env` | `.env` was not created | `cp .env.example .env` inside the project folder |
| `pull access denied` for `narrowcast-nb/app` | The image was not built yet | Run step 2, then step 3 |
| `pull access denied` for `narrowcast-nb/oai-nbiot` | Step 4 is missing or failed | Run step 4 and check `docker images` |
| `no space left on device` | Disk full | Free space and repeat the step that failed |
| `internal compiler error: Killed` during a build *(not reproduced)* | The system ran out of memory | Close other programs or add swap, then repeat |
| Permission errors in `data/` | Docker created the folder as `root` | `sudo chown -R $USER data` |

### Services and panel

| Symptom | Cause | Fix |
|---|---|---|
| `port is already allocated` | Another program uses the port | Set `APP_PORT`, `WEBUI_PORT`, `MQTT_PORT` or `LAB_PORT` in `.env` |
| `Pool overlaps with other one` *(not reproduced)* | Another Docker network uses `10.44.0.0/24` | Find it with `docker network ls` and remove it if you no longer need it |
| HSS, PCRF or WebUI restarting in a loop | MongoDB is not running | `docker compose up -d`, then `docker logs nb-mongo` |
| The MME or the eNB cannot connect, also after a reboot *(not reproduced)* | The SCTP kernel module is not loaded | `sudo modprobe sctp`; to keep it after rebooting: `echo sctp \| sudo tee /etc/modules-load.d/sctp.conf`. Check `docker logs nb-mme` |
| «El simulador (nb-simlab) no responde» (the lab simulator is not answering) | `nb-simlab` is stopped | `docker compose up -d simlab`, then `docker logs nb-simlab` |

### Laboratory

**The badge says «OAI apagado» (OAI is off).** It means only that `data/oai-lab/oai.log` has not been written in the last 15 seconds:

| Situation | How to tell | Fix |
|---|---|---|
| Idle | You have not pressed **Registrar nodo** yet | Nothing: this is normal, the button starts OAI |
| First start, or the container was recreated | Container is `Up`; `oai.log` has no `eNB arrancando` line yet | Wait for the preparation (1 to 2 minutes or more), then press **Registrar nodo** again |
| The container does not exist | «El contenedor nb-oai-lab no existe» | Run step 5 |
| The container stopped by itself | `docker ps -a` shows `Exited (N)` | See the exit codes below |

| Other message | Meaning | Fix |
|---|---|---|
| «La SIM del nodo no está dada de alta en el HSS» | The node's SIM is not provisioned | Press **Preparar**, then **Registrar nodo** |
| Node rejected with reason `OAI usado` | OAI accepts one node per start | Press **Registrar nodo** again; the panel restarts OAI |
| «Ya hay una operación en curso» | A previous action is still running | Wait for it to finish |
| Errors in `data/oai-lab/prepare.log` | The preparation failed, but may still be marked as done | `docker rm -f nb-oai-lab`, then repeat step 5 |

**Exit codes of `nb-oai-lab`**

| Code | Meaning | What to do |
|---|---|---|
| 0 or 143 | Stopped normally | Nothing |
| 132 | Illegal instruction *(not reproduced)* | Check AVX2 (see Requirements) and build the image on the same PC that runs it |
| 137 | Killed; also seen after a forced stop | `docker inspect -f '{{.State.OOMKilled}}' nb-oai-lab` prints `true` if memory ran out |
| 139 | OAI crashed (segmentation fault) | Press **Registrar nodo** again; if it repeats, report it |

Windows and WSL have not been tested; WSL kernels may lack SCTP *(not reproduced)*.

### Reporting a problem

Run this in the project folder. It starts the lab eNB (fake radio, nothing is transmitted), waits three minutes and collects everything into `diagnostico.txt`:

```bash
docker compose --profile oailab create oai-lab
docker start nb-oai-lab
sleep 180
{
  uname -a; grep -c avx2 /proc/cpuinfo; df -h .
  docker images | grep -E 'narrowcast|REPOSITORY'
  docker ps -a --format '{{.Names}}  {{.Status}}'
  docker inspect -f 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' nb-oai-lab
  ls -l data/oai-lab/
  tail -n 30 data/oai-lab/prepare.log
  tail -n 60 data/oai-lab/oai.log
  docker logs --tail 30 nb-mme
} > diagnostico.txt 2>&1
docker stop nb-oai-lab
```

Send that file together with the command you ran and the exact message you saw. Never send your `.env`, and look through the file before posting it publicly: core logs include SIM identifiers (IMSI).

## The real network

- **Real attach procedure.** SIM authentication in the HSS (Milenage), NAS security, session creation and an IP address from a private subnet, using the unmodified Open5GS EPC (MME, HSS, SGW-C/U, PGW-C/U, PCRF, MongoDB).
- **Open-source NB-IoT base station.** OpenAirInterface (`develop-nb-iot`) driving a USRP, in an Ubuntu 16.04 container because the branch does not build on newer systems, with a one-line fix to its S1AP decoder so it completes the attach against Open5GS. Band, frequency and gain come from the RF plan.
- **Telemetry up, commands down.** Temperature, humidity and signal quality flow from an ESP32 with a SIM7080G module over MQTT to the panel; commands (LED, report interval, pump) flow back.
- **RF safety by design.** Radio is off by default. It only turns on with a validated plan, written authorisation, limited gain and a maximum duration, with a press-and-hold transmit button, automatic cut-off and a log of every session.
- **Operations panel.** Subscriber management in the HSS, animated network map, live container logs, device data and the RF plan, in a FastAPI + React panel.
- **Reproducible.** Everything runs in Docker Compose on its own network (`10.44.0.0/24`), with pinned upstream versions.

| Layer | Solution |
|---|---|
| Device | ESP32 with a SIM7080G NB-IoT module driven by AT commands; MQTT. The AT guide also lists BG96 commands, but the firmware does not support it. |
| Radio (eNB) | USRP with OpenAirInterface (`develop-nb-iot`). |
| Core (EPC) | Open5GS v2.7.5, with MongoDB for subscribers. |
| Data | Mosquitto with user and password; topics `nb/<id>/telemetry`, `cmd` and `status`. |
| Operations | Web panel (FastAPI, React + TypeScript) over Docker, MQTT and the RF plan. |
| RF safety | Plan validated by script and by the panel before any transmission; sessions recorded in a CSV. |

Network parameters: PLMN `001/01`, TAC `1`, APN `internet`, UE subnet `10.58.0.0/16`. Real transmission needs a USRP, a module with a SIM and written authorisation for the band and power; the step-by-step path is in [`docs/operacion/puesta-en-marcha.md`](docs/operacion/puesta-en-marcha.md).

## The laboratory: learn it and test it without radio

An irrigation node (ESP32, SIM7080G module, soil, temperature, tank-level and distance sensors, pump) registers through the **real OAI eNB** using a fake radio, then sends **real MQTT through the GTP-U tunnel** of OAI and the core. It needs no USRP and emits nothing, so it is the safest way to understand the network before touching RF.

- **Watch a real attach, step by step**, with each message animated across the layers it crosses and contrasted with what the core logged.
- **Open the UE.** Firmware as C code with the running function highlighted, the module's AT console, an isometric scene with sensors you can move (the pump reacts), and the three SIM tests with their IMSI and keys.
- **Open the RAN.** The OAI protocol stack (S1AP, RRC, PDCP, RLC, MAC, PHY, GTP-U) with its real log and its **NB-IoT radio parameters**: band, DL/UL, EARFCN, host carrier, NPRACH, NPDCCH, paging, gain.
- **Change the radio and see the consequences.** Another band, or the node farther from the eNB: signal level, coverage level (CE0/1/2), repetitions, latency, energy, a band the module does not support, or no coverage. Parameters are really loaded by OAI (the eNB restarts); the effects are a labelled model.
- **Open the core**, with its real interfaces and a minimal phone that subscribes to MQTT and commands the node.
- **Follow the user plane:** per-message UPF byte counters prove each packet crossed the core.
- **Break it on purpose:** cloned SIM, intruder and detach, each against the real HSS and MME.

<p align="center">
  <img src="docs/img/lab-network.png" alt="The lab: irrigation node, OAI eNB and Open5GS core, with a telemetry packet crossing the user plane" width="900"><br>
  <sub><b>The laboratory running:</b> an irrigation node registered through the real OAI eNB, with a telemetry packet travelling through the GTP-U tunnel to the broker and the phone.</sub>
</p>

<p align="center">
  <img src="docs/img/lab-user-plane.png" alt="User-plane log with per-message UPF byte counters" width="900"><br>
  <sub><b>User-plane log:</b> the control-plane log stays empty for data, so each message is backed by the UPF packet and byte counters.</sub>
</p>

## Real and simulated, stated plainly

| | Real network (with USRP) | Laboratory (no radio) |
|---|---|---|
| **Core** | Open5GS, unmodified | The same, unmodified |
| **eNB** | OAI with a USRP, emitting RF | OAI's RRC, S1AP, GTP-U and MAC, with a fake radio and an injector; one simulated random access per start |
| **NAS and data** | Real, over the air | Real: Milenage, EIA2, MQTT through the GTP-U tunnel with an IP from the PGW-C |
| **Radio parameters** | Written to OAI's configuration | The same, loaded when the eNB starts |
| **Radio effects** | Physical | **Modelled**, not measured: path loss, RSRP, coverage level, repetitions, latency, energy |
| **Device** | ESP32 and module, real | ESP32 logic reproduced in Python (C code shown, not run); sensors are sliders |

The lab exercises the software of the network, not the physical layer.

## Control panel

A web UI at <http://127.0.0.1:8080> that follows the system light/dark theme, with a side menu showing the state of each part.

- **Laboratory:** the irrigation node on real OAI and Open5GS, as described above.
- **Summary:** animated map of the network (ESP32 → eNB → MME/SGW/PGW → Mosquitto → panel); click a node for its role, interfaces and logs.
- **Subscribers:** create, edit, delete and CSV-import SIMs (with a downloadable template) in the HSS database, and watch each SIM's registration light up as the core logs it. K and OPc are never displayed.
- **Core:** animated EPC architecture with real interfaces, ports and parameters, and the attach procedure replayable step by step.
- **eNB (OAI):** the eNB protocol stack (S1AP/GTP-U, RRC, PDCP, RLC, MAC, NB-IoT PHY, UHD) with downlink and uplink paths, start-up sequence, parameters taken from the RF plan and the live log.
- **Radio:** the RF plan in three steps, with a button to return to safe values, and a transmit button that requires a valid plan, two human confirmations (free carrier, authorised by) and press-and-hold; it cuts off when the maximum duration is reached.
- **IoT link:** the ESP32 and its module animated, UE registration and MQTT broker status, every telemetry field with its trend, raw messages, and commands to the node.
- **Help:** built-in guides for radio, module, data and the lab.

## Modules

| Module | Location | Role |
|---|---|---|
| Open5GS core | `config/open5gs/`, `docker/open5gs/`, `docker/webui/` | Full EPC and WebUI (port 9999) to register SIMs. |
| Subscriber provisioning | `provisioning/` | Loads the test subscriber into MongoDB at start-up. |
| NB-IoT eNB | `docker/oai-nbiot/`, `config/oai/`, `scripts/oai-enb-start.sh` | OAI image and eNB start-up, with band, frequency and gain taken from the RF plan. |
| Virtual radio | `config/srsran/`, `docker/srsran4g/`, `scripts/sim.sh`, `scripts/validate.sh` | Simulated eNB and UE (srsRAN 4G) to validate the core without emitting RF. |
| RF rules | `rf-plan.example.yaml`, `scripts/rf-check.sh`, `scripts/rf-run.sh` | Plan validation, automatic cut-off by duration and session log. |
| MQTT broker | `mosquitto/` | Messaging between the device and the panel. |
| Control panel | `app/` | FastAPI backend and React frontend (`app/web/`), plus a device simulator (`fake_device.py`). |
| **Laboratory** | `app/simlab/`, `app/web/src/lab/`, `lab/oai-fakerf/` | The didactic core of the project: irrigation node simulator, NAS engine, radio model, fake-radio and injector hooks for OAI, and the UE/RAN/Core views. |
| Firmware | `firmware/esp32-nbiot/` | ESP32 code (Arduino/PlatformIO): modem over AT, DHT22 sensor, LED and MQTT. |
| Documentation | `docs/` | Concepts, operation, architecture, laboratory and project status. |

## Project layout

```
compose.yaml            services (profile `sim` = virtual radio, `radio` = NB-IoT eNB, `oailab` = lab eNB)
.env.example            variables (copy to .env)
rf-plan.example.yaml    RF plan template (stored as data/rf-plan.yaml)
config/                 Open5GS, srsRAN and OAI configuration
provisioning/           subscriber provisioning in MongoDB
app/                    control panel (FastAPI + React/TypeScript in app/web/), device simulator, simlab/ (lab)
lab/oai-fakerf/         fake radio, injector and downlink relay hooks for OAI
mosquitto/              MQTT broker configuration
firmware/               ESP32 code
data/                   RF plan and session log (not versioned)
docker/                 Dockerfiles (open5gs, srsran4g, webui, oai-nbiot)
scripts/                sim.sh, validate.sh, rf-check.sh, rf-run.sh, oai-enb-start.sh, oai-lab-start.sh
docs/                   documentation, organised by topic
```

`.env`, `data/`, `firmware/**/secrets.h` and `.pcap` files are not versioned.

## Documentation

Everything is in [`docs/`](docs/README.md), organised by topic (documents are written in Spanish):

| Topic | Document |
|---|---|
| Concepts | [`introduccion.md`](docs/conceptos/introduccion.md) (start here), [`fundamentos.md`](docs/conceptos/fundamentos.md): NB-IoT, EPC, SIM, SDR, glossary, exercises |
| Operation | [`puesta-en-marcha.md`](docs/operacion/puesta-en-marcha.md), [`docker-y-compilacion.md`](docs/operacion/docker-y-compilacion.md), [`panel.md`](docs/operacion/panel.md), [`seguridad-rf.md`](docs/operacion/seguridad-rf.md), [`preguntas-frecuentes.md`](docs/operacion/preguntas-frecuentes.md) |
| Architecture | [`vision-general.md`](docs/arquitectura/vision-general.md), [`open5gs.md`](docs/arquitectura/open5gs.md), [`oai.md`](docs/arquitectura/oai.md), [`integracion.md`](docs/arquitectura/integracion.md), [`modificaciones-oai-open5gs.md`](docs/arquitectura/modificaciones-oai-open5gs.md) (what was changed in Open5GS and OAI, and what was not), [`codigo-propio.md`](docs/arquitectura/codigo-propio.md) |
| Laboratory | [`implementacion.md`](docs/laboratorio/implementacion.md), [`radio-nbiot.md`](docs/laboratorio/radio-nbiot.md), [`pruebas-oai.md`](docs/laboratorio/pruebas-oai.md) |
| Project | [`plan.md`](docs/proyecto/plan.md), [`estado.md`](docs/proyecto/estado.md) (status and verification) |

## Tech

Open5GS v2.7.5, OpenAirInterface (`develop-nb-iot`), srsRAN 4G, Mosquitto, MongoDB, FastAPI, React 18, TypeScript, Vite, framer-motion, Docker Compose, ESP32 (Arduino, TinyGSM, PubSubClient).

## Data and attribution

Open5GS is AGPL-3.0, OpenAirInterface is under the OAI Public License v1.0, and srsRAN 4G is AGPL-3.0; this repository contains only configuration, build files and the project's own code, and builds those projects from their upstream sources at pinned commits.

## License

MIT
