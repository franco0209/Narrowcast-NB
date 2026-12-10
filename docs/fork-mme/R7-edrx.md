# R7 — eDRX: negociación por NAS

**Estado: NO implementado.**

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork es **local**: todavía no está publicado.
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
El UE puede pedir un ciclo DRX extendido en inactividad (eDRX) en el Attach o TAU con el IE "Extended DRX parameters"; la red lo acepta devolviéndolo (TS 24.301 §5.3.12).

## Estado en v2.7.5
- El IE existe en la biblioteca (`extended_drx_parameters`, `lib/nas/eps/message.h:210, 303, 507, 612`) [Leído].
- El MME nunca lo lee ni lo escribe: 0 resultados para `extended_drx` en todo `src/` [Leído]. El mantenedor de Open5GS también lo dice en los issues #108, #490 y #763 [Fuente].

## Qué se actualizó
Nada todavía.

## Cambio previsto
Misma estructura que R5 (opción de configuración apagada por defecto, almacenamiento por UE, eco del valor en el Accept).

## Fuera de alcance
**Aplicar eDRX en el paging de la RAN** (que el eNB paginado use el ciclo extendido) no está en este requisito: solo la negociación NAS.

## Pruebas
**TC-09**: eDRX solicitado → Accept con `extended_drx_parameters` (o ausente si está deshabilitado). Estado esperado en upstream: FAIL. No existe aún.
