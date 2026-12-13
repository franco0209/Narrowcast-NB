# Arquitectura

Fuente de datos: `compose.yaml`, `config/` y los `Dockerfile`. Versiones y commits fijados: `docker/*/Dockerfile` y `compose.yaml`.

```mermaid
flowchart LR
  subgraph RAN["RAN (una a la vez)"]
    PY["eNB/UE emulados (pycrate)<br/>conformance/"]
    LAB["eNB OAI + radio falsa<br/>lab/oai-fakerf/"]
    SIM["eNB/UE virtuales srsRAN<br/>perfil sim"]
    HW["Módulo NB-IoT + USRP + eNB OAI<br/>perfil radio"]
  end
  subgraph CORE["EPC Open5GS (fork NB-IoT)"]
    MME --- HSS
    MME --- SGWC["SGW-C"]
    SGWC --- PGWC["PGW-C"]
    PGWC --- PCRF
    SGWC --- SGWU["SGW-U"]
    SGWU --- PGWU["PGW-U"]
  end
  PY -- S1AP --> MME
  LAB -- "S1AP / S1-U" --> MME
  SIM -- "S1AP / S1-U" --> MME
  HW -- "S1AP / S1-U" --> MME
  PGWU -- SGi --> MQ["Mosquitto"] --- PANEL["Panel web"]
```

| Interfaz | Protocolo |
|---|---|
| S1-MME | S1AP sobre SCTP 36412 |
| S1-U | GTP-U, UDP 2152 |
| S6a, Gx | Diameter |
| S11, S5 | GTPv2-C |
| SGi | TUN `ogstun` |

## Qué es real y qué no

| RAN | Naturaleza | Qué demuestra | Qué NO demuestra |
|---|---|---|---|
| pycrate (`conformance/`) | Simulado: S1AP y NAS desde ASN.1 | Comportamiento del MME, original frente al fork | Que un módulo real se comporte así |
| OAI + radio falsa | Software real, radio falsa | RRC, S1AP, GTP-U y NAS de OAI contra el core | Capa física, ni datos por PDCP/RLC/MAC |
| srsRAN virtual | LTE, radio virtual | El core con un UE LTE | Nada de NB-IoT |
| USRP + módulo | Medido | La cadena completa | Todavía sin registro por radio |

El modelo de efectos de radio del laboratorio del panel (RSRP, cobertura, repeticiones, energía) es **modelado**: nunca es un resultado.

## Límites de diseño conocidos
- El S1AP de OAI es R10.5 (anterior a NB-IoT): el eNB no puede declararse NB-IoT; el MME lo marca por configuración (`mme.nbiot.enb_id`).
- OAI transmite el ancla NB-IoT fija en el PRB 22; en campo solo sirven 25 PRB.
- OAI no implementa paging: un dispositivo dormido no recibe datos de bajada a través de él.
