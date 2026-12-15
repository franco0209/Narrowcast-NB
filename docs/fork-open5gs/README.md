# Fork de Open5GS para NB-IoT: requisitos

Open5GS v2.7.5 no soporta NB-IoT: el MME no usa T3324, eDRX, CP-CIoT ni el tipo de acceso NB-IoT (`grep` sin resultados en todo `src/` [Leído]). Para el paper 1 se extiende el núcleo en un fork, **un commit por requisito**, cada uno con su caso de conformidad. Este directorio documenta cada requisito: qué exige la especificación, cómo estaba el código, qué se cambió y cómo se probó.

> El fork está publicado en <https://github.com/franco0209/open5gs-nbiot> (rama `main`, desarrollada como `nbiot/v2.7.5`). Los parches no se incluyen aquí: son obra derivada de Open5GS (AGPL-3.0) y llevarán su propia licencia cuando se publiquen.

## Qué componentes cambian

| Componente | Cambio | Requisitos |
|---|---|---|
| **MME** (`src/mme`, 14 archivos) | Casi todo el trabajo: marca de eNB, RAT type en S6a/S11, timers, PSM, eDRX, restricción de acceso, bearers dedicados | R1–R9 |
| **SMF** (`src/smf`, 4 archivos) | Acepta el RAT NB-IoT en S5/S8 (el original rechaza el Attach) y lo informa por Gx/Gy | R2 |
| **HSS** | **Sin cambios de código.** Ya enviaba el RAT recibido y `Access-Restriction-Data` (`hss-s6a-path.c:369`); para R8 basta con la suscripción en la base de datos | R2, R8 |

## Estado

| Req. | Qué | Estado | Documento |
|---|---|---|---|
| R1 | Marcar un eNB como NB-IoT por configuración | **Implementado y probado** | [R1](R1-marca-enb-nbiot.md) |
| R2 | RAT type NB-IoT en S6a, S11 y Gx/Gy (Gn fuera; requiere cambio en el SMF) | **Implementado y probado (Gy sin medir)** | [R2](R2-rat-type.md) |
| R3 | Timers NAS +240 s (EMM) / +180 s (ESM) en NB-S1 | **Implementado; medido en 4 de 5 timers** | [R3](R3-timers-nbs1.md) |
| R4 | EPS network feature support | **Opción implementada (apagada por defecto); sin verificar con módulo real** | [R4](R4-network-feature-support.md) |
| **R5** | **PSM: T3324 y T3412 extendido** | **Implementado y probado (Attach, TAU y timer de alcanzabilidad)** | [R5](R5-psm.md) |
| R6 | UE en PSM: sin paging | **Implementado y probado** | [R6](R6-ue-psm-sin-paging.md) |
| R7 | eDRX por NAS | **Implementado y probado (Attach y TAU)** | [R7](R7-edrx.md) |
| R8 | Respetar "NB-IoT no permitido" (candidato) | **Implementado y probado (Attach y TAU)** | [R8](R8-acceso-nbiot-prohibido.md) |
| R9 | NB-S1: la red no abre bearers dedicados (añadido, obligatorio) | **Implementado y probado** | [R9](R9-sin-bearers-dedicados.md) |

**Brecha principal:** CP-CIoT es obligatorio para la red en NB-S1 (TS 24.301 §5.3.15) y el fork no lo implementa: no es todavía una red NB-S1 conforme.

## Próximos pasos
Qué falta, por qué y qué tan factible es (huecos del fork actual, CP-CIoT y validación con módulo real): [hoja-de-ruta.md](hoja-de-ruta.md).

## Alcance
Dentro: negociación NAS en el MME (marca de eNB, RAT type, timers, PSM, eDRX). **Fuera:** datos por NAS (CP-CIoT completo), SCEF/T6a, IP-less y el paging eDRX en la RAN.

## Cómo se comprueba cada requisito
Con un emulador de eNB y UE hecho con pycrate que codifica S1AP y NAS desde el ASN.1 y ejecuta los mismos casos contra el Open5GS original y contra el fork. Cada caso esperado como fallo en el original se marca como fallo estricto: si upstream empezara a pasarlo, la prueba avisa. Si un caso falla por el banco y no por el MME, se distingue (no cuenta como brecha).

Hoy existen **TC-01** (marca de eNB), **TC-11** (RAT type, con captura de paquetes), **TC-04** (timers +240 s, medidos con retransmisiones), **TC-09** (eDRX en Attach y TAU), **TC-12** (abonado «NB-IoT no permitido»), **TC-13** (S1-U data transfer), **TC-12t** (restricción en TAU), **TC-14** (sin bearers dedicados en NB-S1), **TC-02** y **TC-03** (PSM en Attach y TAU), **TC-06** y **TC-03r** (regresión), **TC-07** y **TC-07t** (con PSM apagado, el Accept es idéntico al original) **TC-05t** (timer de alcanzabilidad) y **TC-05**, **TC-05c**, **TC-05d** (sin paging con T3324 expirado y sus controles). El banco está en [`conformance/`](../../conformance/README.md), con instrucciones para reproducir cada caso.

## Límites generales
- Todo se ha probado con un UE emulado por software contra el MME real: **no hay módulo NB-IoT real**. Desde R2 se captura tráfico con el `tcpdump` de la imagen (solo para TC-11).
- Lo que el código "no hace" es lectura estática hasta que el caso de conformidad correspondiente lo mida.
- Qué hace un módulo NB-IoT real cuando la red no ofrece CP-CIoT sigue **sin verificar** (ver R4).
