# R1 — Marcar un eNB como NB-IoT

**Estado: IMPLEMENTADO y probado.** Commit del fork: `bdae464` (`mme: [R1] mark eNBs as NB-IoT from configuration (mme.nbiot.enb_id)`), 4 archivos.

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork está publicado en <https://github.com/franco0209/open5gs-nbiot> (rama `main`).
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
Un MME que soporta NB-S1 debe saber que el UE usa NB-S1 para aplicar reglas distintas (TS 24.301 §4.7). El eNB de OAI usa S1AP R10.5, anterior a NB-IoT, y no puede declararse NB-IoT por sí mismo [Fuente: docs del proyecto], así que la marca tiene que venir de la **configuración del MME**.

## Estado en v2.7.5
- `mme_enb_t` no tiene ningún campo que indique el tipo de acceso (`src/mme/mme-context.h:243-268`) [Leído].
- El manejo de S1 Setup lee Global eNB ID, TA soportadas y PagingDRX, y nada sobre NB-IoT (`src/mme/s1ap-handler.c`, ~:97-164) [Leído].
- Verificación del hueco: `grep -rniE "nb_iot|nbiot|NB-IoT" src/mme` → 0 resultados [Leído].

## Qué se actualizó
| Archivo | Cambio |
|---|---|
| `mme-context.h` | `mme_enb_t.nbiot` (marca por eNB) y `mme_self()->nbiot` (lista de hasta 16 eNB ID); prototipo `mme_enb_id_is_nbiot()` |
| `mme-context.c` | Parseo de `mme.nbiot.enb_id` (lista; acepta decimal o hexadecimal, p. ej. `0x1A2B3`) y la función `mme_enb_id_is_nbiot()` |
| `s1ap-handler.c` | Al aceptar el S1 Setup, `enb->nbiot` se rellena según el eNB ID, y se registra `eNB-S1[...] ENB_ID[n] marked NB-IoT` |

```yaml
mme:
  nbiot:
    enb_id:
      - 0x1A2B3
```

## Decisiones
- La marca se hace por **eNB ID** (no por TAC): un TAC puede compartirse entre eNB NB-IoT y LTE.
- Sin la clave `nbiot`, ningún eNB se marca y el comportamiento es el original.
- **R1 por sí solo no cambia ningún mensaje**: solo guarda la marca y la registra. R2, R3, R4 y R8 la consumen.

## Pruebas (MME real, 5 ejecuciones, resultados idénticos)
- **TC-01**: con `nbiot.enb_id: [0x1A2B3]`, el eNB 107187 (0x1A2B3) queda marcado y el 107188 no; ambos completan el Attach. **PASS**.
- Regresión completa sin cambios en las tres configuraciones: fork con PSM (8 pasan), fork con PSM apagado y upstream (las brechas esperadas siguen fallando como se espera).
- La prueba solo ve el efecto en el **log** del MME; no hay otro efecto observable hasta R2–R4.

## Sin verificar
- Que el valor del eNB ID del log coincida con el de un eNB OAI real (se probó con el eNB emulado).
- El límite de 16 IDs: no se probó el desbordamiento.
- Marcar por TAC u otra regla: no implementado.
