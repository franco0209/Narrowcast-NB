# R5 — PSM: negociar T3324 y T3412 extendido

**Estado: IMPLEMENTADO para Attach y probado. TAU escrito pero sin probar.**
Commit: `255d8ef` (`mme: [R5] negotiate PSM (T3324 and extended T3412) in Attach and TAU`), 6 archivos, +147 −2.

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork es **local**: todavía no está publicado.
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
Un UE puede pedir PSM en el Attach o en el TAU incluyendo T3324 (tiempo despierto tras quedar inactivo). La red acepta devolviendo T3324 (TS 24.301 §5.3.11). El MME incluye T3324 solo si el UE lo pidió y el MME acepta PSM; puede incluir T3412 extendido solo si el UE indicó soporte en "MS network feature support" (§5.5.1.2.4; §5.5.3.2.4 para TAU).

## Estado antes
Los IEs existían en la biblioteca (`lib/nas/eps/message.h:208-210, 301-303, 505-507, 610-612`) pero el MME no los leía ni escribía. **Medido** (TC-02): el MME aceptaba el Attach con PSM pedido y devolvía un Accept sin T3324 ni T3412 extendido.

## Qué se actualizó
| Archivo | Cambio |
|---|---|
| `mme-context.h` | Opción `mme.psm.enabled`; por UE: lo pedido (`t3324`, `t3412_ext`, soporte de timers extendidos) y lo concedido |
| `mme-context.c` | Parseo de `psm:`/`enabled` en el YAML (apagado por defecto); `mme_ue_psm_store_request()`, `mme_ue_psm_decide()` y `mme_ue_periodic_tau_sec()` |
| `emm-handler.c` | Copia T3324, T3412 extendido y la marca de timers extendidos desde el Attach Request y el TAU Request |
| `emm-build.c` | Añade T3324 y T3412 extendido al Attach Accept y al TAU Accept cuando se concedieron |
| `emm-sm.c`, `s1ap-handler.c` | Una línea cada uno: el timer de alcanzabilidad usa el periodo de TAU **negociado** + 240 s en vez del T3412 de la configuración |

## Política de concesión
- Con `mme.psm.enabled: false` (por defecto) no cambia nada.
- Si el UE pidió T3324 (unidad distinta de "deactivated"), se devuelve **el mismo valor**.
- T3412 extendido solo si además se concedió T3324, el UE declaró "extended periodic timers" y lo pidió. El bit de "extended periodic timers" es el menos significativo del nibble (`lib/nas/eps/types.h:457-461`).
- Sin límites configurables: la política es copiar lo pedido.

## Por qué se tocó el timer de alcanzabilidad
Con T3412 extendido de 1 h, el MME seguiría usando `t3412 + 240 s` (~13 min) y desregistraría al UE mientras duerme [Leído, `emm-sm.c:210-217`].

## Pruebas (ejecutadas contra el MME real, 5 ejecuciones por configuración)
| Configuración | TC-06 (regresión) | TC-02 (PSM) | TC-07 (apagado = upstream) |
|---|---|---|---|
| Upstream | PASS | FAIL esperado (brecha) | — |
| Fork, PSM apagado | PASS | FAIL esperado | PASS (Attach Accept idéntico, campos variables enmascarados) |
| Fork, PSM activado | PASS | **PASS**: T3324 = 60 s y T3412 ext = 1 h | — |

Cada resultado guarda el hash del binario del MME en ejecución, y el banco se niega a correr como "upstream" si no es el de la imagen.

## Sin verificar
- **TAU**: el código está escrito, pero el banco no tiene TAU (TC-03 no existe). No afirmar R5 para TAU.
- **Timer de alcanzabilidad**: solo compilado; no se observó su expiración (tardaría más de 1 h).
- **T3324 se concede pero no se aplica**: el MME sigue paginando a un UE en PSM (R6).
- El UE emulado es LTE con los IEs de PSM, no un UE NB-S1; no hay módulo real; sin captura de paquetes.
