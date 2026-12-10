# R3 — Timers NAS del MME: +240 s (EMM) y +180 s (ESM) en NB-S1

**Estado: NO implementado.**

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork es **local**: todavía no está publicado.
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
Nada todavía.

## Cambio previsto
Sumar 240 s / 180 s a la duración al arrancar cada timer cuando el eNB del UE está marcado NB-IoT (depende de R1, ya implementado: `enb->nbiot`), sin tocar la tabla estática.

## Pruebas
**TC-04a** (EMM: primer intervalo de T3450 y T3460 = base + 240 s) y **TC-04b** (ESM: T3489 = 4 + 180 s). Son lentas (~4-5 min cada una) y van a una ejecución nocturna. Ninguna existe aún.
