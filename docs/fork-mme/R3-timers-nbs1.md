# R3 — Timers NAS del MME: +240 s (EMM) y +180 s (ESM) en NB-S1

**Estado: IMPLEMENTADO; medido en T3460, T3450, T3470 y T3489. T3422 implementado pero sin medir (no se puede provocar en este lab).** Commit del fork: `ec4b6bc` (`mme: [R3] add 240 s (EMM) / 180 s (ESM) to NAS timers for NB-S1 UEs`), 4 archivos.

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork está publicado en <https://github.com/franco0209/open5gs-nbiot> (rama `main`).
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
TS 24.301 §4.7: un MME que soporta NB-S1 y hace señalización NAS con un UE en NB-S1 debe calcular los timers aplicables de la tabla 10.2.2 **más 240 s** y los de la tabla 10.3.2 **más 180 s**. El valor se calcula al iniciar el procedimiento NAS y no se recalcula hasta que termina, se reinicia o se aborta.

## Estado en v2.7.5
Tabla estática, sin distinguir el modo (`src/mme/mme-timer.c:26-50`) [Leído]:
| Timer | Valor en Open5GS | Valor por defecto en la especificación (T3489: tabla 10.3.2; el resto: tabla 10.2.2) |
|---|---|---|
| T3413 (paging) | 2 s | dependiente de la red |
| T3422 (Detach Request) | 3 s | 6 s |
| T3450 (Attach/TAU Accept) | 6 s | 6 s |
| T3460 (Authentication/SMC) | 3 s | 6 s |
| T3470 (Identity Request) | 3 s | 6 s |
| T3489 (ESM Information Request) | 4 s | 4 s |

- El MME solo tiene un timer ESM, T3489. T3485, T3486 y T3495 **no existen** en `src/mme` (0 coincidencias) [Leído].
- Uso: `emm-sm.c:1775` (T3450, `mme_timer_cfg(MME_TIMER_T3450)->duration`), reintentos en `emm-sm.c:110, 159, 183, 197, 1233, 1474, 1751` y `esm-sm.c:249-262` [Leído].

## Hallazgos que condicionan la prueba
1. **Los valores base de Open5GS no son los de la especificación** (T3422, T3460 y T3470: 3 s frente a 6 s). La prueba debe fijar cuál es la referencia: lo esperado en NB-S1 es la base de Open5GS + 240 s, no la de la especificación.
2. **T3413 y T3415** son "dependientes de la red" y la NOTA 8 de la tabla matiza su cálculo en NB-S1. No se debe asumir +240 s sin revisar esa interpretación.

## Qué se actualizó
| Archivo | Cambio |
|---|---|
| `mme-timer.h/.c` | Nueva `mme_timer_duration(mme_ue, id)`: devuelve la duración base y le suma **240 s** (T3422, T3450, T3460, T3470) o **180 s** (T3489) si el UE entró por un eNB marcado NB-IoT (R1) |
| `nas-path.c`, `emm-sm.c` | Los 8 puntos donde se arrancaban esos timers usan ahora `mme_timer_duration()` en vez de la duración fija |

- Se calcula **en cada arranque** del timer, también en las retransmisiones, como pide §4.7 (se calcula al iniciar el procedimiento).
- El número de reintentos (`max_count`) no cambia.
- Sin eNB marcado (o sin la lista `nbiot`), la duración es la original.

## Decisión sobre T3413 (paging)
**No se modificó.** La tabla 10.2.2 lo marca con la NOTA 8: «en NB-S1 el valor se calcula con un valor de timer NAS **dependiente de la red**» (texto de la especificación, líneas 25928-25929 de la extracción), no con +240 s fijos. Es una decisión del operador y queda fuera de este requisito. T3415 no existe en el MME.

## Pruebas (MME real)
Se mide el tiempo hasta la **primera retransmisión** del mensaje al que el eNB emulado no responde:
| Caso | eNB | Esperado | Medido |
|---|---|---|---|
| T3460: Authentication Request sin respuesta | no marcado | 3 s | **3,0 s** |
| T3450: Attach Accept sin Attach Complete | no marcado | 6 s | **6,0 s** |
| T3460 | NB-IoT (`0x1A2B3`) | 3 + 240 = 243 s | **243,0 s** |
| T3450 | NB-IoT (`0x1A2B3`) | 6 + 240 = 246 s | **246,0 s** |
| T3470: Identity Request sin respuesta (Attach con un GUTI desconocido) | no marcado | 3 s | **3,0 s** |
| T3489: ESM Information Request sin respuesta (PDN Connectivity con *ESM information transfer flag*) | no marcado | 4 s | **4,0 s** |
| T3470 | NB-IoT (`0x1A2B3`) | 3 + 240 = 243 s | **243,0 s** |
| T3489 (ESM, +180 s) | NB-IoT (`0x1A2B3`) | 4 + 180 = 184 s | **184,0 s** |

Los casos de T3470 y T3489 se añadieron en la fase A3 de la [hoja de ruta](hoja-de-ruta.md). Los casos de NB-IoT son lentos (~4 min cada uno; `RUN_SLOW=1`). La regresión completa pasa en las tres configuraciones.

## Sin verificar
- **T3422** (Detach Request iniciado por la red): usa `mme_timer_duration()` como los demás, pero **no se puede provocar en este lab**. El MME solo inicia un Detach si el HSS envía un Cancel Location; el HSS de Open5GS solo lo hace con *change streams* de MongoDB, y el Mongo del lab no es un replica set (`NoReplicationEnabled`, comprobado). El Detach explícito del MME no está implementado en Open5GS (`mme-path.c:53`). Medirlo exigiría reconfigurar MongoDB como replica set.
- **Valores base de Open5GS**: T3422, T3460 y T3470 usan 3 s, no los 6 s de la tabla; se mantienen y la prueba usa la base de Open5GS + 240 s.
- **Qué pasa si el eNB cambia de tipo con el UE conectado** (traspaso entre eNB NB-IoT y LTE): no se probó.
- Medición con un UE emulado, no con un módulo real (un UE real también debe esperar más: ver §4.7 para el UE).
