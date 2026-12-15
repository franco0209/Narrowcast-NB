# R8 — Respetar "NB-IoT no permitido" de la suscripción (candidato)

**Estado: IMPLEMENTADO y probado (Attach y TAU). Es un candidato propuesto en el diseño, no un requisito del plan original.** Commit del fork: `mme: [R8] reject NB-IoT access for subscribers with 'NB-IoT not allowed'` (3 archivos).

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
- Aplica al Attach y, desde la corrección A1, también al TAU con seguridad NAS vigente (ver abajo).

## Hallazgo: abonados normales no se ven afectados
El abonado de prueba normal tiene `access_restriction_data = 32` (`HO_TO_NON_3GPP_ACCESS_NOT_ALLOWED`); el bit de NB-IoT es `64` (`1<<6`), así que no coinciden.

## Pruebas (MME real; 5 ejecuciones por configuración; mismos resultados)
Abonado de prueba **001010000020002** (clon del normal, con `access_restriction_data = 64`; mismas claves de prueba).
| Caso | Upstream | Fork, sin lista `nbiot` | Fork, activo |
|---|---|---|---|
| **TC-12**: ese abonado entra por un eNB NB-IoT | FAIL esperado (el MME acepta) | FAIL esperado | **PASS**: Attach Reject, causa EMM **13** |
| **TC-12c** (control): el mismo abonado por un eNB **no** marcado | PASS (acepta) | PASS | PASS (acepta: la restricción solo vale para NB-IoT) |
| Regresión (R1–R7) | PASS | PASS | PASS |

## Corrección A1: el TAU con seguridad vigente (commit del fork `19d86823d`)
**Problema [Leído]:** un TAU con seguridad NAS vigente se acepta sin consultar al HSS (`emm-sm.c:703-745`), y la restricción no se guardaba en el contexto del UE. Un abonado restringido que se registraba por un eNB LTE y hacía TAU por un eNB NB-IoT **no era rechazado**. La primera versión de este documento afirmaba lo contrario.

**Cambio:** `mme_ue->access_restriction_data` guarda la restricción del último ULA; una función común, `mme_s6a_nbiot_restriction_cause()`, decide la causa, y `emm-sm.c` la comprueba en el TAU (TAU Reject) antes de la rama de seguridad.

| Caso (5 ejecuciones por configuración) | Upstream | Fork, sin lista `nbiot` | Fork |
|---|---|---|---|
| **TC-12t**: abonado restringido, Attach por `0x1A2B4` (LTE), reposo y TAU por `0x1A2B3` (NB-IoT), seguridad vigente | FAIL esperado (TAU Accept) | FAIL esperado | **PASS**: TAU Reject, causa 13 |
| **TC-12tc** (control): abonado normal en el mismo recorrido | PASS (TAU Accept) | PASS | PASS |

Nota del banco: para este caso el emulador admite un salto de hasta 3 en el número de secuencia NAS de bajada (un *EMM Information* que no contaba). El MAC se sigue verificando con el contador resultante.

## Sin verificar
- **Causa EMM 13: confirmada como conforme (fase A6).** TS 29.272 v13.12.0 (descargado de ETSI, `evidencia/t9-ts29272/`):
  - La tabla A.2 («condición detectada», que es este caso: el HSS contesta bien pero la suscripción trae la restricción) no tiene una fila propia para restricciones de acceso por RAT.
  - La regla más cercana, la tabla A.1 para `DIAMETER_ERROR_RAT_NOT_ALLOWED`, admite **#15, #13 o #12**, «depending on operator's choice» (NOTA 1).
  - TS 24.301 no fija una causa para restricciones de acceso fuera de las emergencias (líneas 6298-6302 y 9106).
  - Se mantiene la 13, que es la que Open5GS ya usa para ese error. Un operador podría preferir la 15 («No suitable cells in tracking area»), que hace que el UE busque otra área.
  - TS 29.272 (línea 2034) pide al MME **reemplazar** la restricción guardada al recibir una nueva; la corrección A1 lo hace así.
- El TAU que sí pasa por el HSS (tras un Security Mode) usa el mismo camino que el Attach, pero no se midió aparte.
- El abonado restringido es un registro de prueba en la base de datos del lab; el WebUI de Open5GS puede no ofrecer ese campo.
- UE emulado, no un módulo real.
