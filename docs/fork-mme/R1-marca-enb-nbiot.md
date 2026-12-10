# R1 — Marcar un eNB como NB-IoT

**Estado: NO implementado.**

> Fork: `open5gs-nbiot`, rama `nbiot/v2.7.5` sobre Open5GS v2.7.5 (`7dfd9a39649700c24c22f1978ed7a35541a72cca`). El fork es **local**: todavía no está publicado.
> Etiquetas: **[Leído]** visto en el código o en el PDF de la especificación · **[Medido]** visto en una prueba ejecutada · **[Inferencia]** · **[Sin verificar]**.
> Especificación citada: ETSI TS 124 301 v13.12.0 (Release 13). Los números de línea del código son de v2.7.5.

## Qué exige
Un MME que soporta NB-S1 debe saber que el UE usa NB-S1 para aplicar reglas distintas (TS 24.301 §4.7). El eNB de OAI usa S1AP R10.5, anterior a NB-IoT, y no puede declararse NB-IoT por sí mismo [Fuente: docs del proyecto], así que la marca tiene que venir de la **configuración del MME**.

## Estado en v2.7.5
- `mme_enb_t` no tiene ningún campo que indique el tipo de acceso (`src/mme/mme-context.h:243-268`) [Leído].
- El manejo de S1 Setup lee Global eNB ID, TA soportadas y PagingDRX, y nada sobre NB-IoT (`src/mme/s1ap-handler.c`, ~:97-164) [Leído].
- Verificación del hueco: `grep -rniE "nb_iot|nbiot|NB-IoT" src/mme` → 0 resultados [Leído].

## Qué se actualizó
Nada todavía.

## Cambio previsto
Una lista en `mme.yaml` (por Global eNB ID o por TAC) con `nbiot: true`, y un campo `bool nbiot` en `mme_enb_t` rellenado al aceptar el S1 Setup. El bloque `time:` de `mme-context.c:2482-2496` sirve de patrón de parseo [Leído].
Con la marca apagada, el comportamiento debe ser idéntico al original.

## Pruebas
- **TC-01** (eNB marcado → Attach Accept con bits correctos) y **TC-07** (eNB no marcado → respuesta idéntica a upstream). Ninguna existe aún.
- Los casos de R2 y R3 dependen de esta marca.
