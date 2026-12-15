# R6 — UE en PSM: no alcanzable, sin paging

**Estado: IMPLEMENTADO y probado (Attach, UE inactivo, dato de bajada).**
Commit del fork: `c74e273` (`mme: [R6] do not page a UE in PSM after T3324 expired`), 4 archivos, +35 −1.

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5. El fork está publicado en <https://github.com/franco0209/open5gs-nbiot> (rama `main`).
> Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**. Especificación: TS 24.301 §5.3.11, TS 23.401 §4.3.22, TS 29.274.

## Qué exige
Tras pasar a inactivo y expirar T3324, el UE en PSM no es alcanzable: el MME no debe paginarlo y debe tratar el dato de bajada como destinatario no alcanzable.

## Estado antes (v2.7.5)
Con el UE en ECM-IDLE, una *Downlink Data Notification* **siempre** paginaba: no había ninguna comprobación de PSM (`src/mme/mme-s11-handler.c`, rama `if (ECM_IDLE(mme_ue))`) [Leído]. Con R5, T3324 se concedía pero no se usaba.

## Qué se actualizó
| Archivo | Cambio |
|---|---|
| `mme-context.h` | Campo `psm.idle_since` (instante en que el UE pasó a inactivo) y prototipos `mme_ue_psm_mark_idle()` y `mme_ue_psm_unreachable()` |
| `mme-context.c` | `mme_ue_psm_mark_idle()` guarda la hora solo si se concedió T3324; `mme_ue_psm_unreachable()` devuelve verdadero si el UE está inactivo y ya pasó T3324 (unidades GPRS timer 2: 2 s, 1 min, decihora) |
| `s1ap-handler.c` | Una línea: al liberar el contexto S1 y arrancar el timer de alcanzabilidad, se marca el UE como inactivo |
| `mme-s11-handler.c` | En la Downlink Data Notification, si el UE es inalcanzable por PSM, **no se pagina**: se responde al SGW con la causa `Unable to page UE` (90) y se registra `UE in PSM (T3324 expired): no paging` |

## Decisiones
- **No se creó un timer nuevo**: se compara la hora actual con `idle_since + T3324` solo cuando llega un dato de bajada. Menos estado y sin carreras con otros timers.
- Con `mme.psm.enabled: false` (por defecto) T3324 nunca se concede, `idle_since` queda en 0 y el comportamiento es el original.
- La causa 90 `Unable to page UE` es una **elección mía** entre las causas existentes de TS 29.274 [Inferencia]; no se verificó con un SGW que reaccione a ella.

## Pruebas (MME real, 5 ejecuciones por configuración, resultados idénticos)
| Caso | Fork, PSM activo | Fork, PSM apagado | Upstream |
|---|---|---|---|
| TC-05: T3324 = 2 s, UE inactivo 4 s, dato de bajada → **sin** `Paging` S1AP y línea de log | **PASS** | no aplica | no aplica |
| TC-05c (control): T3324 = 1 min, dato de bajada al 1 s → **sí** hay `Paging` | **PASS** | no aplica | no aplica |
| TC-05d (control): T3324 pedido pero no concedido → **sí** hay `Paging` | no aplica | PASS | PASS |
| Regresión (TC-06, TC-03r, TC-07, TC-07t…) | PASS | PASS | PASS |

El dato de bajada es un `ping` real desde el PGW-U hacia la IP del UE; el paging se detecta como mensaje `Paging` recibido por el eNB emulado. Cada resultado guarda el hash del binario del MME en ejecución. Patch: `evidencia/t7-fork/patches/0002-…`.

## Ampliación (fase A5): despertar y unidades de T3324
Sin cambios en el código del fork: solo pruebas nuevas (el banco aprendió a enviar Service Request con MAC corto y a incluir el S-TMSI en el `InitialUEMessage`, como hace un eNB real).
| Caso (fork con PSM activo) | Resultado |
|---|---|
| **TC-05w-tau**: T3324 = 2 s; tras 4 s inactivo (inalcanzable) el UE despierta en otro eNB con un TAU que pide T3324 = 1 min; vuelve a reposo; dato de bajada inmediato | **PASS**: hay paging |
| **TC-05w-sr**: igual, pero despierta con un **Service Request** (sin renegociar PSM) | **PASS**: hay paging. Como el UE ya llevaba más de 2 s inactivo antes de despertar, esto demuestra que el conteo de T3324 se reinicia al volver a reposo |
| **TC-05h**: T3324 = 1 decihora (`0x41`); dato de bajada a los 5 s | **PASS**: concedido `0x41` y hay paging (la unidad no se interpreta como segundos) |
| **TC-05hs** (lenta, ~6 min): mismo T3324; dato de bajada a los 365 s | **PASS**: sin paging y `no paging` en el log del MME |

## Sin verificar
- **Un fallo no explicado**: en una tanda de 3 ejecuciones del fork falló una vez un caso (no se guardó cuál); no se reprodujo en 18 ejecuciones siguientes. Sospeché una carrera del banco al leer la IP del UE desde el log del SMF y la corregí (espera a una sesión nueva); después, 10 + 5 ejecuciones sin fallos. La causa **no está confirmada**.
- La reacción del SGW a la causa 90 y qué pasa con el dato en búfer: no se midió (solo se ve que el MME no pagina).
- El UE sigue siendo un UE LTE emulado, sin módulo real.
