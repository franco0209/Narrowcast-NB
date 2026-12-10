# R8 — Respetar "NB-IoT no permitido" de la suscripción (candidato)

**Estado: NO implementado. Es un candidato propuesto en el diseño, no un requisito del plan original.**

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork es **local**: todavía no está publicado.
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué es
El HSS puede marcar a un abonado con la restricción de acceso "NB-IoT not allowed" (Access-Restriction-Data, TS 29.272). Un MME que soporta NB-IoT debería rechazar el acceso de ese abonado desde un eNB NB-IoT.

## Estado en v2.7.5
- La constante existe: `OGS_ACCESS_RESTRICTION_NB_IOT_NOT_ALLOWED` en `lib/proto/types.h:828` [Leído].
- Ninguna referencia a `OGS_ACCESS_RESTRICTION_*` en `src/mme` (0 coincidencias) [Leído].

## Qué se actualizó
Nada todavía.

## Sin leer
No se leyó `src/mme/mme-s6a-handler.c` más allá de la línea 64, que es donde llegan los datos de suscripción. Antes de diseñar el cambio hay que ver cómo se guardan las restricciones por UE.

## Cambio previsto
Depende de R1 (saber que el eNB es NB-IoT). Rechazar el Attach con la causa adecuada si el abonado tiene la restricción.

## Pruebas
**TC-14** (propuesto): abonado con restricción desde un eNB marcado → Attach Reject. No existe aún.
