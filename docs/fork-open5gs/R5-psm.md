# R5 — PSM: negociar T3324 y T3412 extendido

**Estado: IMPLEMENTADO y probado en Attach y en TAU. El timer de alcanzabilidad también se midió.**
Commit: `255d8ef` (`mme: [R5] negotiate PSM (T3324 and extended T3412) in Attach and TAU`), 6 archivos, +147 −2.

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork está publicado en <https://github.com/franco0209/open5gs-nbiot> (rama `main`).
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

## Pruebas (ejecutadas contra el MME real, 5 ejecuciones por configuración, mismos resultados en las 5)
| Caso | Upstream | Fork, PSM apagado | Fork, PSM activado |
|---|---|---|---|
| TC-06 Attach LTE mínimo (regresión) | PASS | PASS | PASS |
| TC-02 Attach pidiendo PSM | FAIL esperado (brecha) | FAIL esperado | **PASS**: T3324 = 60 s y T3412 ext = 1 h (los pedidos) |
| TC-03r TAU sin PSM (regresión) | PASS | PASS | PASS |
| TC-03 TAU pidiendo PSM | FAIL esperado (brecha) | FAIL esperado | **PASS**: mismos valores en el TAU Accept |
| TC-07 Attach Accept idéntico a upstream | — | PASS | — |
| TC-07t TAU Accept idéntico a upstream | — | PASS | — |
| TC-05t timer de alcanzabilidad (lento, ~4 min) | no ejecutado | no aplica | **PASS**: expiró a **242,1 s** con T3412 ext = 2 s (esperado 2 + 240 = 242 s) |

- En TC-07 y TC-07t se enmascaran los campos que cambian en cada corrida (M-TMSI y la IP del UE).
- TC-05t: el UE libera su contexto (pasa a inactivo) y se mide hasta el mensaje `Mobile Reachable timer expired` del log del MME. Con la configuración original (T3412 = 540 s) el timer sería de 780 s; ese valor se **calculó** de la configuración y no se midió en upstream.
- Cada resultado guarda el hash del binario del MME en ejecución, y el banco se niega a correr como "upstream" si no es el de la imagen.

## Sin verificar
- **La expiración se midió solo para T3412 extendido = 2 s**, no para 1 h (el valor de la prueba de Attach y TAU). Lo que se demuestra es que el timer usa el periodo negociado, no que 1 h funcione por separado.
- **Implicit detach**: no se esperó al segundo timer (otros ~242 s); solo se observó la expiración del primero.
- T3324 se concede y se aplica desde R6 (sin paging con T3324 expirado): ver [R6](R6-ue-psm-sin-paging.md).
- El TAU se probó con el UE conectado tras el Attach (no con un TAU periódico desde inactivo ni con cambio de TA real).
- El UE emulado es LTE con los IEs de PSM, no un UE NB-S1; no hay módulo real; sin captura de paquetes.
