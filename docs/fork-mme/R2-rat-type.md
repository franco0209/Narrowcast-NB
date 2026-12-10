# R2 — RAT type NB-IoT hacia el HSS y el SGW

**Estado: IMPLEMENTADO y probado para S6a y S11, con un cambio necesario en el SMF. Gn queda fuera.** Commits del fork: `250d3c6` (`mme: [R2] …`, 3 archivos) y `8fdea43` (`smf: [R2] …`, 1 archivo).

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork está publicado en <https://github.com/franco0209/open5gs-nbiot> (rama `main`).
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
Cuando el UE entra por un eNB NB-IoT, el MME debe indicar el tipo de acceso NB-IoT en S6a (hacia el HSS) y en S11 (hacia el SGW). Ref.: TS 29.272 y TS 29.274. El MME **no** habla Gx: ese RAT lo deriva el PGW-C desde S5 [Leído].

## Estado antes (v2.7.5)
RAT fijado a EUTRAN: S6a `mme-fd-path.c:1265` (`OGS_DIAM_RAT_TYPE_EUTRAN`), S11 `mme-s11-build.c:106` (`OGS_GTP2_RAT_TYPE_EUTRAN`) y Gn `mme-gn-build.c:290`. Las constantes NB-IoT ya existían en `lib/` [Leído].

## Corrección al plan: Gn queda fuera
GTPv1 **no define ningún RAT NB-IoT** (`lib/gtp/v1/types.h` solo tiene `OGS_GTP1_RAT_TYPE_EUTRAN`), y Gn es la interfaz de interconexión con SGSN. Se deja EUTRAN. [Leído]

## Qué se actualizó
| Archivo | Cambio |
|---|---|
| `mme-context.c/.h` | `mme_enb_ue_is_nbiot()` y `mme_ue_is_nbiot()`: ¿el UE entró por un eNB marcado en R1? |
| `mme-fd-path.c` | El ULR de S6a lleva RAT-Type 1005 (EUTRAN-NB-IoT) si el eNB está marcado; 1004 si no |
| `mme-s11-build.c` | El Create Session Request de S11 lleva RAT 8 (NB-IoT) si el eNB está marcado; 6 si no |
| `smf/context.c` | **Cambio fuera del MME**: el SMF trata el RAT 8 recibido en S5/S8 como EUTRAN al crear la sesión |

## Hallazgo medido: el SMF original rechaza RAT NB-IoT
Con el MME del fork y el SMF original, el Attach desde un eNB marcado **falla**: el PGW-C registra `Unknown RAT Type [8]` (`smf/s5c-handler.c:186`) y el SGW-C contesta con error (**TC-11s**, medido). El SMF usa el RAT en unos 20 sitios (Gx, S6b, Gy, construcción de mensajes…) y solo admite EUTRAN y WLAN. Por eso R2 en S11 **no es solo del MME**.

La corrección es mínima y deliberada: normalizar a EUTRAN a la entrada, de modo que el resto del SMF sigue como antes. **Consecuencia:** el SMF sigue anunciando EUTRAN (no NB-IoT) hacia el PCRF por Gx y hacia el cobro por Gy. Distinguirlo ahí es trabajo aparte.

## Pruebas (MME real; 5-10 ejecuciones por configuración; mismos resultados)
Se captura el tráfico con el `tcpdump` de la imagen, desde un contenedor que comparte la red del MME (no hacen falta privilegios en el host), y se analiza el pcap (GTPv2 Create Session Request y AVP RAT-Type de Diameter).
| Caso | Resultado |
|---|---|
| **TC-11** (fork + SMF del fork, `nbiot.enb_id: [0x1A2B3]`): eNB marcado → RAT GTP **8** y Diameter **1005**; eNB no marcado → **6** y **1004**; ambos hacen Attach | **PASS** |
| **TC-11n** (control, sin lista `nbiot`, y upstream): RAT 6 / 1004 | PASS |
| **TC-11s** (fork con SMF original): Attach desde eNB marcado falla y el PGW-C registra `Unknown RAT Type [8]` | hallazgo reproducible |
| Regresión de todo lo anterior (R1, R5, R6) | PASS en todas las configuraciones |

## Un fallo del banco, corregido
En la primera tanda, una de 5 ejecuciones de `fork-psm-off` falló: el banco detectó un RAT `[6, 3]`. Era un **falso positivo del banco** (mi patrón de bytes sueltos coincidió con otros datos del paquete), no del MME. Lo sustituí por un análisis real del pcap (IPv4/UDP, cabecera GTPv2, mensaje tipo 32, recorrido de IEs) y repetí: 10/10 sin fallos en `fork-psm-off`. Diameter sigue detectándose por un patrón de 16 bytes (flags, longitud, vendor 3GPP y valor), mucho más específico.

## Sin verificar
- El HSS y el SGW-C solo ven el RAT; no se probó que el HSS real de un operador lo use.
- El SMF original sigue rechazando RAT 8: un despliegue sin el parche del SMF no es compatible con R2.
- RAT en otras rutas de S11 (p. ej. Modify Bearer o traspasos): no se probó.
- Gx y Gy hacia el PCRF/cobro: siguen en EUTRAN.
