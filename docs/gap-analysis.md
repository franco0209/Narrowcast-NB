# Brechas del MME

Fuente de datos: documentos de [fork-mme](fork-mme/README.md), donde están las cláusulas, los archivos y las salvedades. Base: Open5GS v2.7.5; especificación TS 24.301 v13.12.0. Fork: <https://github.com/franco0209/open5gs-nbiot>.

| Req. | Exigencia | Referencia | v2.7.5 | Fork | Casos | Salvedad principal |
|---|---|---|---|---|---|---|
| [R1](fork-mme/R1-marca-enb-nbiot.md) | Distinguir los UE NB-S1 | 24.301 §4.7 | No | Marca por configuración | TC-01 | Límite de 16 ID sin probar |
| [R2](fork-mme/R2-rat-type.md) | RAT type NB-IoT | TS 29.272, 29.274 | EUTRAN fijo | S6a, S11, Gx (requiere cambio en el SMF) | TC-11 | Gy sin medir; Gn fuera |
| [R3](fork-mme/R3-timers-nbs1.md) | Timers NAS +240 s / +180 s | 24.301 §4.7 | No | Sí | TC-04 | T3422 sin medir; T3413 sin cambiar |
| [R4](fork-mme/R4-network-feature-support.md) | EPS network feature support | 24.301 §9.9.3.12A | Sin bit S1-U | Opción, apagada por defecto | TC-13 | Sin módulo real |
| [R5](fork-mme/R5-psm.md) | PSM: T3324 y T3412 extendido | 24.301 §5.3.11 | No | Sí | TC-02, TC-03, TC-05t | Sin límites configurables |
| [R6](fork-mme/R6-ue-psm-sin-paging.md) | Sin paging a un UE en PSM | TS 23.401 §4.3.22 | No | Sí | TC-05 | Reacción del SGW sin verificar |
| [R7](fork-mme/R7-edrx.md) | eDRX por NAS | 24.301 §5.3.12 | No | Solo negociación | TC-09 | No se aplica al paging |
| [R8](fork-mme/R8-acceso-nbiot-prohibido.md) | Respetar «NB-IoT no permitido» | TS 29.272 | No | Sí | TC-12 | Añadido al plan |
| [R9](fork-mme/R9-sin-bearers-dedicados.md) | Sin bearers dedicados en NB-S1 | 24.301 §5.5.1.1 | No | Sí | TC-14 | Añadido al plan |

**Brecha que queda:** CP-CIoT es obligatorio para la red en NB-S1 (§5.3.15) y el fork no lo implementa: **no es todavía una red NB-S1 conforme** y el artículo debe decirlo. Plan: [hoja de ruta](fork-mme/hoja-de-ruta.md).
