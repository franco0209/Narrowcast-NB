# Registro de afirmaciones

Única tabla de estado del proyecto. Ninguna afirmación técnica del artículo sin una fila aquí.

**Naturaleza:** MEDIDO · SIMULADO · MODELADO · LEÍDO (código o especificación).
**Estado:** PASS · FAIL · PENDIENTE · NOT_TESTED · MODELADO.
Los ID no se reutilizan. «Archivada: no» significa que la evidencia no está en este repositorio y no basta para citarla en el artículo.

## Núcleo

| ID | Afirmación | Naturaleza | Estado | Evidencia | Archivada | Fecha |
|---|---|---|---|---|---|---|
| C-01 | El EPC Open5GS arranca y S6a, Gx y PFCP funcionan entre contenedores | MEDIDO | PASS | `docker compose up -d` | no | 2026-12-12 |
| C-02 | Attach completo con UE virtual srsRAN y ping por el túnel | SIMULADO | PENDIENTE | `scripts/validate.sh` exige `Attach complete` desde la corrección del falso positivo; falta una corrida nueva | no | — |
| C-03 | Open5GS v2.7.5 no usa T3324, eDRX, CP-CIoT ni el tipo de acceso NB-IoT | LEÍDO | PASS | [fork-open5gs](docs/fork-open5gs/README.md) | sí | 2026-12-10 |
| C-04 | El fork cumple R1–R9 según los casos TC del banco | SIMULADO | PASS, con las salvedades de cada R | [`conformance/`](conformance/README.md), [fork-open5gs](docs/fork-open5gs/README.md). No se re-ejecutó al reorganizar la documentación | tests sí; JSON de corridas no | 2026-12-10 |
| C-05 | El núcleo marca como NB-IoT el eNB OAI real (`ENB_ID[3584]`) | MEDIDO | PASS | [prueba de campo](docs/campo.md) | no | 2026-12-10 |

## OAI

| ID | Afirmación | Naturaleza | Estado | Evidencia | Archivada | Fecha |
|---|---|---|---|---|---|---|
| C-10 | El decodificador S1AP R10.5 descarta el ICS Request con Masked-IMEISV; con `return -1` → `break` lo procesa | MEDIDO | PASS | [parches de OAI](docker/oai-nbiot/README.md) | no | 2026-12-10 |
| C-11 | Registro de un nodo por el eNB OAI (radio falsa) contra el core: ICS Response, datos MQTT y ping | SIMULADO | PASS | 4 registros consecutivos (2026-12) | no | 2026-12-10 |
| C-12 | Con los parches de SIB1 y N_RB_DL (laboratorio, 50 PRB) el registro completa | SIMULADO | PASS en 1 de 2 intentos; el que falló no llegó a `Attach complete` y no se diagnosticó | — | no | 2026-12-12 |
| C-13 | Antes del parche, el SIB1-NB transmitido anunciaba banda 28 con la celda en banda 8; después, 8 | MEDIDO (banda base, radio falsa) | PASS | Mensaje que OAI entrega a la capa física (no decodificado de la señal) | no | 2026-12-12 |
| C-14 | Antes del parche, el MIB-NB transmitía `eutra-CRS-SequenceInfo` 8 pese a la corrección anterior; después, 26 | MEDIDO (banda base) | PASS | Ídem. El 26 no se ha contrastado con TS 36.213 | no | 2026-12-12 |
| C-15 | NPSS y NSSS salen en las subtramas y el PRB esperados | MEDIDO (banda base) | PASS | Ídem | no | 2026-12-12 |
| C-16 | OAI no implementa el paging | LEÍDO | PASS | [parches de OAI](docker/oai-nbiot/README.md) | sí | 2026-12-10 |
| C-17 | Inyectar RRC antes de ~40 s tras arrancar OAI provoca SIGSEGV | MEDIDO | observado, sin estadística | `SETTLE_S` en `app/simlab/oai.py` | no | — |

## Campo

| ID | Afirmación | Naturaleza | Estado | Evidencia | Archivada | Fecha |
|---|---|---|---|---|---|---|
| C-20 | OAI se mantiene 300 s en el aire con X300 | MEDIDO | FAIL: solo 1 de las 6 sesiones en la PC de laboratorio llegó a 300 s | [prueba de campo](docs/campo.md) | no | 2026-12-10 |
| C-21 | En la sesión 6 el módulo marcó `CSQ 24` (con `CEREG 2,0`) en 12 de 27 sondeos | MEDIDO | observado; **sin interpretar** | resumen de la sesión 6; falta el orden en `modem.log` | no | 2026-12-10 |
| C-22 | Un módulo NB-IoT comercial se registra contra OAI + fork | MEDIDO | PASS con fix21 | [Registro del SIM7000G](docs/bitacoras/2026-12-16.md) | privada | 2026-12-16 |
| C-23 | Potencia real y espectro emitidos por el USRP | MEDIDO | NOT_TESTED | — | — | — |
| C-24 | Un receptor independiente (srsRAN 23.11) decodifica MIB, SIB1 y SIB2 de la señal de OAI (capa física de campo: banda 8, 25 PRB; red cambiada a 001/01 porque el MME local rechaza 999/70), sin ruido y **compensando 500 Hz**. Sin compensar, solo el MIB | MEDIDO (radio falsa) | PASS | Captura de 15 s; receptor con su búfer de archivo corregido; sin seguimiento de frecuencia en modo archivo | no | 2026-12-13 |
| C-25 | OAI escribe datos sobre las señales de referencia (símbolos 5, 7 y 12) en NPDSCH y NPDCCH. Con la fase corregida (C-27) y ruido añadido (SNR −6 dB a 1,92 Msps) el SIB2 falla 3 de 3 veces sin parche y ninguna con él | MEDIDO (ruido simulado) | PASS | `patch-nbiot-nrs.py`; 3 semillas, un solo receptor, solo ruido blanco | no | 2026-12-13 |
| C-27 | En modo in-band OAI no aplica a NPDSCH/NPDCCH la rotación de fase por símbolo que TS 36.211 §10.2.8 asigna a la estación base; un receptor lo ve como un desfase de unos 500 Hz | MEDIDO (radio falsa) y LEÍDO | sin corregir; efecto sobre un módulo real no comprobado | Norma V14.2.0; decodificación con y sin compensación | no | 2026-12-13 |
| C-26 | OAI anuncia modo in-band (mismo PCI) pero no transmite ninguna señal LTE, ni CRS. Si un módulo las usa, su recepción empeoraría | HIPÓTESIS | no comprobado con un módulo | Símbolos de control vacíos en la captura | no | 2026-12-13 |
| C-28 | El SIM7000G entregó un datagrama UDP de 20 bytes al PGW-U mediante CP2 | MEDIDO | PASS para una entrega de subida | [Sesión 121242](docs/bitacoras/2026-12-16.md) | privada | 2026-12-16 |

## Modelos

| ID | Afirmación | Naturaleza | Estado |
|---|---|---|---|
| C-30 | RSRP, CE0/1/2, repeticiones, latencia y energía del laboratorio | MODELADO | MODELADO: prohibido en Resultados |
