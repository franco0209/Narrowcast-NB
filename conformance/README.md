# Banco de conformidad NB-IoT del MME

Banco de pruebas que hace de **eNB y UE emulados** frente al núcleo Open5GS del laboratorio: codifica S1AP y NAS desde el ASN.1 con [pycrate](https://github.com/pycrate-org/pycrate), autentica con Milenage y protege el NAS con EIA2 ([CryptoMobile](https://github.com/mitshell/CryptoMobile)). Ejecuta los **mismos casos** contra el Open5GS v2.7.5 original y contra el fork [`open5gs-nbiot`](https://github.com/franco0209/open5gs-nbiot), y guarda un JSON por caso con el hash del binario que respondió.

Es la herramienta con la que se midió cada requisito del fork; los resultados y su interpretación están en [`docs/fork-open5gs/`](../docs/fork-open5gs/README.md).

## Qué prueba y qué no
- Prueba el **MME real** (y, según el caso, el SMF, el HSS y el plano de datos) frente a mensajes S1AP/NAS correctos.
- **No** prueba la radio ni un módulo NB-IoT real: el UE emulado es un UE LTE que añade los IEs de NB-IoT (PSM, eDRX…).
- Cada caso distingue dos tipos de fallo: `GapAssertion` (el MME no cumple un requisito: brecha) y `BenchError` (falla el banco o una precondición; no cuenta como brecha).

## Requisitos
- El laboratorio de Narrowcast-NB en marcha (`docker compose up -d` en la raíz del repo), con el MME en `10.44.0.10`.
- Python 3 (probado con 3.14) y las dependencias exactas: `python3 -m venv .venv && .venv/bin/pip install -r requirements.freeze.txt`.
- Docker accesible sin `sudo` (el banco lee logs, calcula hashes de binarios y captura tráfico con el `tcpdump` de la imagen de Open5GS, sin privilegios en el host).
- Los **abonados de prueba** dados de alta en el HSS y sus claves en `.secrets/` (no se versiona; ver abajo).

## Abonados de prueba y claves
Cada archivo de `.secrets/` describe un abonado (mismo formato que [`ejemplo-abonado.json`](ejemplo-abonado.json)):

| Archivo | IMSI | Para qué |
|---|---|---|
| `tc_ue.json` | 001010000020001 | Abonado normal (casi todos los casos) |
| `tc_ue_restringido.json` | 001010000020002 | Mismas claves, con `access_restriction_data = 64` (NB-IoT no permitido): R8 |
| `tc_ue_pcc.json` | 001010000020003 | Mismas claves, con una regla PCC de QCI 1 (el núcleo pide un bearer dedicado): R9 |

Las claves deben coincidir con las del HSS. `.secrets/` está en `.gitignore`: **no subas claves al repositorio**.

## Destinos (`TARGET`)
El banco comprueba que el binario en ejecución corresponde al destino declarado y se niega a seguir si no.

| `TARGET` | Qué debe estar corriendo | Uso |
|---|---|---|
| `upstream` | MME y SMF originales de la imagen | Referencia: las brechas deben aparecer |
| `fork-psm-off` | MME del fork, configuración original (sin opciones NB-IoT) | Con todo apagado, el fork se comporta igual que el original |
| `fork` | MME y SMF del fork + `compose/mme.fork.yaml` (PSM, eDRX, lista `nbiot`, S1-U data) | Las brechas deben desaparecer |
| `fork-stock-smf` | MME del fork con SMF original | Solo TC-11s: el SMF original rechaza el RAT NB-IoT |

La imagen del núcleo (`narrowcast-nb/open5gs:local`) ya se construye **desde el fork** (ver el README del repo), así que con ella corriendo y `compose/mme.fork.yaml` montado el destino es `fork`. La referencia `upstream` es la imagen `narrowcast-nb/open5gs-upstream:local` (Open5GS original; cómo construirla en el README del repo; otra etiqueta con `UPSTREAM_IMAGE`). Para comparar, el MME original se arranca con `OPEN5GS_IMAGE=narrowcast-nb/open5gs-upstream:local docker compose up -d --no-deps --force-recreate mme pgwc`.

Alternativa para desarrollar el fork sin reconstruir la imagen: montar binarios recién compilados (`FORK_BUILD` = directorio de compilación del fork), desde la raíz del repo:

```bash
export FORK_BUILD=/ruta/al/build
# fork completo
docker compose -f compose.yaml -f conformance/compose/fork-mme.yaml -f conformance/compose/fork-smf.yaml \
  -f conformance/compose/fork-opciones.yaml up -d --no-deps --force-recreate mme pgwc
# volver al original
docker compose up -d --no-deps --force-recreate mme pgwc
```

## Ejecutar

```bash
cd conformance
TARGET=upstream .venv/bin/python -m pytest -q -p no:cacheprovider -rx tests
RUN_SLOW=1 TARGET=fork .venv/bin/python -m pytest -q -p no:cacheprovider -k tc04 tests   # incluye los casos lentos (~4-7 min cada uno)
```

Variables: `MME_HOST` (por defecto `10.44.0.10`), `UPSTREAM_IMAGE` (por defecto `narrowcast-nb/open5gs-upstream:local`), `UE_FILE`, `EVID_ROOT` (por defecto `conformance/resultados/`, ignorado por git), `NARROWCAST_DIR` (raíz del repo), `FORK_SRC` (clon del fork, para anotar su commit en cada resultado), `RUN_SLOW=1` (casos que esperan la expiración real de un timer).

Los casos que se esperan como fallo en el original están marcados `xfail(strict=True, raises=GapAssertion)`: si el original empezara a cumplirlos, la prueba avisa.

## Casos

| Caso | Requisito | Qué comprueba |
|---|---|---|
| TC-06, TC-03r | — | Regresión: Attach y TAU LTE mínimos |
| TC-07, TC-07t | — | Con las opciones apagadas, el Attach/TAU Accept del fork es idéntico al original |
| TC-01 | R1 | Un eNB listado en `mme.nbiot.enb_id` queda marcado como NB-IoT; uno no listado, no |
| TC-11, TC-11n, TC-11s, TC-11g, TC-11gn | R2 | RAT type NB-IoT en S6a, S11 y Gx (captura de paquetes); el SMF original lo rechaza |
| TC-04, TC-04x | R3 | Primera retransmisión de T3460, T3450, T3470 y T3489: base y +240/+180 s en NB-IoT |
| TC-13, TC-13n | R4 | Bit *S1-U data transfer* solo para eNB NB-IoT y solo con la opción |
| TC-02, TC-03, TC-05t | R5 | PSM en Attach y TAU; timer de alcanzabilidad con el periodo negociado |
| TC-05, TC-05c, TC-05d, TC-05w, TC-05h, TC-05hs | R6 | Sin paging tras T3324; con paging antes, sin PSM, tras despertar (TAU o Service Request) y con T3324 en decihoras |
| TC-09, TC-09t, TC-09r | R7 | eDRX negociado en Attach y TAU |
| TC-12, TC-12c, TC-12t, TC-12tc | R8 | Rechazo del abonado «NB-IoT no permitido» en Attach y en TAU con seguridad vigente |
| TC-14, TC-14c | R9 | Sin bearers dedicados en NB-S1; con eNB LTE sí se abren |
| `test_crypto_crosscheck` | — | Milenage, KASME y EIA2 del banco coinciden con los del simulador del laboratorio (`app/simlab`) |

## Estructura
- `nbtest/sctp.py`: transporte SCTP con la biblioteca estándar (PPID 18).
- `nbtest/s1ap.py`: mensajes S1AP (pycrate).
- `nbtest/ue.py`: UE emulado: perfiles de Attach, TAU, Service Request, seguridad NAS.
- `nbtest/enb.py`: eNB emulado: Attach completo o detenido en una fase, TAU (también desde otro eNB), liberación, paging.
- `nbtest/capture.py`: captura y análisis de pcap (GTPv2 Create Session, AVP RAT-Type de Diameter).
- `tests/`: casos y comprobación del destino.
- `compose/`: overrides para montar el fork y su configuración de MME.

## Licencias
El código del banco se distribuye con la licencia MIT del repositorio. Sus dependencias se instalan aparte y conservan sus licencias (pycrate 0.8.1: LGPL v2.1+; CryptoMobile 0.3: GPLv2+).
