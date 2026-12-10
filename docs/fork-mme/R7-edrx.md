# R7 — eDRX: negociación por NAS

**Estado: IMPLEMENTADO y probado en Attach y TAU (solo la negociación NAS).** Commit del fork: `cd5562d` (`mme: [R7] negotiate extended DRX parameters in Attach and TAU`), 4 archivos.

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork está publicado en <https://github.com/franco0209/open5gs-nbiot> (rama `main`).
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
El UE puede pedir un ciclo DRX extendido en inactividad (eDRX) en el Attach o TAU con el IE "Extended DRX parameters"; la red lo acepta devolviéndolo (TS 24.301 §5.3.12).

## Estado en v2.7.5
- El IE existe en la biblioteca (`extended_drx_parameters`, `lib/nas/eps/message.h:210, 303, 507, 612`) [Leído].
- El MME nunca lo lee ni lo escribe: 0 resultados para `extended_drx` en todo `src/` [Leído]. El mantenedor de Open5GS también lo dice en los issues #108, #490 y #763 [Fuente].

## Qué se actualizó
| Archivo | Cambio |
|---|---|
| `mme-context.h` | Opción `mme.edrx.enabled` (apagada por defecto); por UE: lo pedido (`req`, `params`) y si se concedió |
| `mme-context.c` | Parseo de `edrx:`/`enabled` en el YAML; `mme_ue_edrx_store_request()` (guarda lo pedido, solo si el IE tiene longitud 1, la de EPS) y `mme_ue_edrx_decide()` |
| `emm-handler.c` | Lee el IE del Attach Request y del TAU Request |
| `emm-build.c` | Añade el IE al Attach Accept y al TAU Accept cuando se concedió |

```yaml
mme:
  edrx:
    enabled: true
```

**Política:** si el UE pidió eDRX y la opción está activa, se devuelve **el mismo valor**. Cada Attach/TAU renegocia desde cero. Un IE con longitud distinta de 1 (el formato 5GS) se ignora.

## Pruebas (MME real; 5 ejecuciones por configuración, mismos resultados)
| Caso | Upstream | Fork, eDRX apagado | Fork, eDRX activo |
|---|---|---|---|
| TC-09: Attach pidiendo eDRX `0x15` | FAIL esperado (IE ausente) | FAIL esperado | **PASS**: el Accept devuelve `0x15` |
| TC-09t: TAU pidiendo eDRX `0x26` | FAIL esperado | FAIL esperado | **PASS**: el Accept devuelve `0x26` |
| TC-09r: Attach sin pedir eDRX → el IE no aparece | PASS | PASS | PASS |
| Regresión (R1, R2, R3, R5, R6) | PASS | PASS | PASS |

## Un problema del banco, corregido (no del MME ni de R7)
Al añadir TC-09 aparecieron fallos intermitentes (5 de 15 ejecuciones) en tests ajenos a eDRX. El log del MME mostró la causa: el MME libera el contexto S1 en ~1 ms tras el Detach, pero la sesión (Delete Session hacia el SGW-C) sigue en curso; el siguiente test hacía Attach con el mismo IMSI en ese hueco y el MME terminaba con un timeout GTP de 7 s. Correcciones **del banco**: `finish()` espera al `UEContextReleaseCommand` y a la línea `Removed Session`, y se añade una pausa de 1,5 s tras cada test (los tests de UE inactivo cierran la conexión sin Detach). Resultado: **0 fallos en 30 ejecuciones del fork** (antes 5/15 y 4/25 y 1/30 con correcciones parciales). Esos intentos intermedios fallaron y se cuentan aquí.

Queda sin investigar si el MME original debería soportar mejor un re-Attach inmediato del mismo IMSI mientras se borra la sesión anterior; no se tocó.

## Decisión (fase A7): no aplicar eDRX al paging en este laboratorio
Aplicar eDRX al paging exige enviar al eNB el IE *Paging eDRX Information* de S1AP Release 13, y el eNB de OAI del laboratorio usa S1AP Release 10.5: no lo entendería. La alternativa de retener el paging en el núcleo hasta la ventana negociada no tendría efecto medible sin una radio que respete eDRX. **Se deja fuera de alcance a propósito**; R7 queda como negociación NAS, que es lo que un módulo real comprueba en el Attach/TAU.

## Sin verificar
- **El ciclo eDRX no se aplica**: el MME guarda y devuelve el valor, pero el paging hacia el eNB sigue usando el DRX normal (fuera de alcance de R7).
- No se valida el valor: se devuelve el pedido sin acotarlo a lo que la red soporta, ni se comprueba la ventana de paging (PTW) frente a la especificación.
- UE emulado LTE, no un módulo NB-IoT real; no se probó con el IE en formato NB-IoT específico.
