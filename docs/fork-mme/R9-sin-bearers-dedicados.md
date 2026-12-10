# R9 — NB-S1: la red no abre bearers dedicados

**Estado: IMPLEMENTADO y probado.** Añadido tras la [hoja de ruta](hoja-de-ruta.md) (A2); no estaba en el plan original. Commit del fork: `5736af664` (`mme: deny dedicated bearer activation for UEs in NB-S1 mode`), 1 archivo.

> Fork: <https://github.com/franco0209/open5gs-nbiot> (rama `main`).
> Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**. Especificación: ETSI TS 124 301 v13.12.0.

## Qué exige
«In NB-S1 mode the network shall not initiate the activation of dedicated bearers» (TS 24.301 §5.5.1.1, línea 6065 del texto extraído; repetido en §5.5.1.2.4, línea 6335). Es una regla **obligatoria** para la red.

## Estado antes (v2.7.5)
`mme_s11_handle_create_bearer_request()` (`mme-s11-handler.c:891`) aceptaba la petición del SGW sin mirar el tipo de acceso [Leído]. **Medido:** con una regla PCC en la suscripción, el MME pedía al eNB NB-IoT un bearer dedicado (`E-RABSetupRequest`).

## Qué se actualizó
| Archivo | Cambio |
|---|---|
| `mme-s11-handler.c` | Si el UE entró por un eNB marcado NB-IoT (R1), el Create Bearer Request se contesta con la causa GTP **82 `Denied in RAT`** y no se envía nada al UE; se registra `Dedicated bearer denied: UE in NB-S1 mode` |

Sin lista `nbiot`, ningún UE es NB-IoT y el comportamiento es el original.

## Pruebas (MME real; 5 ejecuciones por configuración)
Abonado de prueba **001010000020003**: clon del normal con una regla PCC de QCI 1 (dos flujos UDP), que hace que el core pida un bearer dedicado al crear la sesión.
| Caso | Upstream | Fork, sin lista `nbiot` | Fork |
|---|---|---|---|
| **TC-14**: Attach por el eNB NB-IoT `0x1A2B3` | FAIL esperado (llega `E-RABSetupRequest`) | FAIL esperado | **PASS**: sin `E-RABSetupRequest` y denegación registrada |
| **TC-14c** (control): Attach por el eNB LTE `0x1A2B4` | PASS (el bearer se abre) | PASS | PASS |

TC-14c demuestra que el core realmente pide el bearer; sin ese control, TC-14 podría pasar porque el core no pidiera nada.

## Sin verificar / límites
- El rechazo usa la función genérica de error de Open5GS (solo la causa). El SMF registra `No Bearer`, `No EPS Bearer ID` y `No Bearer Cause` al recibirlo, aunque sigue funcionando (los Attach siguientes pasan). Una respuesta más correcta incluiría el contexto del bearer con la causa (TS 29.274). [Inferencia]
- No se comprobó qué hace el PCRF con el rechazo (si reintenta o anota la regla como no instalada).
- Solo se probó el bearer dedicado pedido al crear la sesión, no uno pedido después por Rx.
