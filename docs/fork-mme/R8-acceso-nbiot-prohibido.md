# R8 — Respetar "NB-IoT no permitido" de la suscripción (candidato)

**Estado: IMPLEMENTADO y probado (Attach). Es un candidato propuesto en el diseño, no un requisito del plan original.** Commit del fork: `mme: [R8] reject NB-IoT access for subscribers with 'NB-IoT not allowed'` (3 archivos).

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork está publicado en <https://github.com/franco0209/open5gs-nbiot> (rama `main`).
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué es
El HSS puede marcar a un abonado con la restricción de acceso "NB-IoT not allowed" (Access-Restriction-Data, TS 29.272). Un MME que soporta NB-IoT debería rechazar el acceso de ese abonado desde un eNB NB-IoT.

## Estado en v2.7.5
- La constante existe: `OGS_ACCESS_RESTRICTION_NB_IOT_NOT_ALLOWED` en `lib/proto/types.h:828` [Leído].
- Ninguna referencia a `OGS_ACCESS_RESTRICTION_*` en `src/mme` (0 coincidencias) [Leído].

## Qué se actualizó
| Archivo | Cambio |
|---|---|
| `mme-fd-path.c` | El MME lee el AVP `Access-Restriction-Data` (1426) de los datos de suscripción del ULA (antes lo ignoraba) y lo guarda en `subscription_data` |
| `mme-s6a-handler.c` | En `mme_s6a_handle_ula()`: si el UE entró por un eNB marcado NB-IoT (R1) y el abonado tiene el bit `NB_IOT_NOT_ALLOWED`, rechaza con la misma causa EMM que Open5GS usa para `DIAMETER_ERROR_RAT_NOT_ALLOWED` y registra `NB-IoT not allowed by subscription` |

- No hay opción nueva: la regla solo actúa con eNB marcados (R1), así que sin lista `nbiot` no cambia nada.
- El HSS **ya enviaba** el AVP si la base de datos tiene `access_restriction_data` (HSS: `hss-s6a-path.c:369`); solo faltaba que el MME lo leyera.
- Aplica al Attach. **No aplica a un TAU con seguridad NAS vigente**: ese TAU se acepta sin consultar al HSS (`emm-sm.c:703-745`) y la restricción no se guarda en el contexto del UE. Corrección pendiente: ver [hoja de ruta, A1](hoja-de-ruta.md#a1-r8-en-el-tau-la-restricción-no-se-aplica-corrección).

## Hallazgo: abonados normales no se ven afectados
El abonado de prueba normal tiene `access_restriction_data = 32` (`HO_TO_NON_3GPP_ACCESS_NOT_ALLOWED`); el bit de NB-IoT es `64` (`1<<6`), así que no coinciden.

## Pruebas (MME real; 5 ejecuciones por configuración; mismos resultados)
Abonado de prueba **001010000020002** (clon del normal, con `access_restriction_data = 64`; mismas claves de prueba).
| Caso | Upstream | Fork, sin lista `nbiot` | Fork, activo |
|---|---|---|---|
| **TC-12**: ese abonado entra por un eNB NB-IoT | FAIL esperado (el MME acepta) | FAIL esperado | **PASS**: Attach Reject, causa EMM **13** |
| **TC-12c** (control): el mismo abonado por un eNB **no** marcado | PASS (acepta) | PASS | PASS (acepta: la restricción solo vale para NB-IoT) |
| Regresión (R1–R7) | PASS | PASS | PASS |

## Sin verificar
- **La causa EMM 13** («Roaming not allowed in this tracking area») es la que Open5GS ya usa para `RAT_NOT_ALLOWED` (`mme-s6a-handler.c`). **No comprobé** que sea la que pide la especificación para este caso (TS 29.272 Anexo A / TS 24.301 5.5.1.2.5); podría ser otra (p. ej. la 15). [Inferencia]
- Solo se probó el Attach. **Corrección:** antes este documento decía que el TAU comparte el camino; no es así cuando la seguridad NAS sigue vigente (hallazgo de la hoja de ruta, A1).
- El abonado restringido es un registro de prueba en la base de datos del lab; el WebUI de Open5GS puede no ofrecer ese campo.
- UE emulado, no un módulo real.
