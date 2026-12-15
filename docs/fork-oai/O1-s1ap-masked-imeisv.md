# O1 — S1AP: aceptar el Initial Context Setup Request con Masked-IMEISV

**Estado: IMPLEMENTADO y medido en laboratorio.** Commit del fork: `09dc827` (`S1AP: no descartar el Initial Context Setup Request por el IE Masked-IMEISV`), 1 archivo.

> Fork: <https://github.com/franco0209/oai-nbiot> sobre OAI `develop-nb-iot` `677bbab`. Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**.

## Qué exige
En S1AP cada IE lleva una criticidad. Un receptor que no reconoce un IE con criticidad *ignore* debe ignorarlo y seguir procesando el mensaje (TS 36.413, manejo de errores de criticidad). Masked-IMEISV (IE 192) se añadió después de la versión de S1AP que usa OAI y va con criticidad *ignore*.

## Estado en `677bbab`
- OAI usa S1AP R10.5. El decodificador lo genera `asn1tostruct.py`, que para cualquier IE desconocido escribe `return -1`: el mensaje entero se descarta [Leído].
- Open5GS añade Masked-IMEISV al Initial Context Setup Request siempre que conoce el IMEISV [Leído].
- **Consecuencia [Medido]:** el eNB descarta el Initial Context Setup Request y el registro no termina ([C-10](../../CLAIMS.md)).

## Qué se cambió
| Archivo | Cambio |
|---|---|
| `openair3/S1AP/MESSAGES/ASN1/asn1tostruct.py` | Solo para `InitialContextSetupRequestIEs`, el caso por defecto genera `break` (omite el IE) en lugar de `return -1` |

El resto de mensajes conserva el comportamiento original: el cambio se limitó al mensaje donde se observó el fallo.

## Pruebas
- **Laboratorio (radio falsa) [Medido]:** sin el cambio el registro no termina; con él se completa el registro, llegan datos MQTT y responde el ping ([C-11](../../CLAIMS.md)).

## Sin verificar
- No se generaliza a otros mensajes: un IE desconocido con criticidad *ignore* en otro mensaje seguiría descartándolo.
- No se distingue la criticidad: un IE desconocido con criticidad *reject* en el Initial Context Setup Request también se omitiría.
