# R2 — RAT type NB-IoT hacia el HSS y el SGW

**Estado: NO implementado.**

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork es **local**: todavía no está publicado.
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
Cuando el UE entra por un eNB NB-IoT, el MME debe indicar el tipo de acceso NB-IoT (EUTRAN-NB-IoT) en las interfaces S6a (hacia el HSS), S11 (hacia el SGW) y Gn. Ref.: TS 29.272 y 29.274. El MME **no** habla Gx: ese RAT lo deriva el PGW-C desde S5 [Leído, corrige el plan original].

## Estado en v2.7.5
El RAT está fijado a EUTRAN en los tres sitios [Leído]:
| Interfaz | Archivo | Constante usada |
|---|---|---|
| S6a | `src/mme/mme-fd-path.c:1265` | `OGS_DIAM_RAT_TYPE_EUTRAN` |
| S11 | `src/mme/mme-s11-build.c:106` | `OGS_GTP2_RAT_TYPE_EUTRAN` |
| Gn | `src/mme/mme-gn-build.c:290` | `OGS_GTP1_RAT_TYPE_EUTRAN` |

Las constantes NB-IoT **ya existen** en `lib/`: `OGS_DIAM_S6A_RAT_TYPE_EUTRAN_NB_IOT` (`lib/diameter/s6a/message.h:49`), `OGS_DIAM_RAT_TYPE_EUTRAN_NB_IoT` (`lib/diameter/common/message.h:97`), `OGS_GTP2_RAT_TYPE_EUTRAN_NB_IOT` (`lib/gtp/v2/types.h:349`) [Leído]. El cambio es solo en `src/mme`.

## Qué se actualizó
Nada todavía.

## Cambio previsto
Elegir la constante según `enb->nbiot` (depende de R1, ya implementado: `enb->nbiot`) en esos tres puntos.

## Pruebas
**TC-11**: el RAT type en el ULR de S6a y en el Create Session de S11 debe ser NB-IoT si el eNB está marcado.
**Limitación:** verificarlo exige ver el tráfico Diameter/GTP-C. `tcpdump` existe en la máquina pero no se pidieron privilegios de captura, y no hay `tshark`. No se debe dar R2 por hecho solo con leer el código.
