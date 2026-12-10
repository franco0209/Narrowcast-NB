# R6 — UE en PSM: no alcanzable, sin paging

**Estado: NO implementado.**

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork es **local**: todavía no está publicado.
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
Tras expirar T3324, un UE en PSM está fuera de alcance: el MME no debe paginarlo (TS 24.301 §5.3.11; TS 23.401 §4.3.22). Los datos de bajada que lleguen deben tratarse como destinatario no alcanzable.

## Estado en v2.7.5
- Con el UE en ECM-IDLE, una *Downlink Data Notification* **siempre** dispara paging: no hay ninguna comprobación de PSM (`src/mme/mme-s11-handler.c:1557-1660`, el paging está en `:1648-1650`) [Leído].
- Existe infraestructura útil: *mobile reachable* e *implicit detach* (`emm-sm.c:210-217` y `:268`; timers creados en `mme-context.c:3550-3559`) [Leído].
- Desde R5, esos timers usan el T3412 extendido negociado, pero **T3324 se concede y no se usa**.

## Qué se actualizó
Nada todavía (solo lo heredado de R5).

## Cambio previsto
Timer de "tiempo activo" T3324 por UE; al expirar, marcar al UE como no alcanzable; en la Downlink Data Notification, no paginar y contestar al SGW con la causa adecuada (o con el IE de duración de buffering, ya descrito en las tablas de `lib/gtp/v2`) [Inferencia: la ruta exacta de respuesta].

## Pruebas
**TC-05**: llega dato de bajada tras T3324 → no hay Paging. Estado esperado en upstream: FAIL [Inferencia, ahora respaldada por la lectura del manejador de Downlink Data Notification]. No existe aún; requiere simular tráfico de bajada hacia el UE.
