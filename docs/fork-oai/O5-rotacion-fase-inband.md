# O5 — Rotación de fase in-band (TS 36.211 §10.2.8)

**Estado: IMPLEMENTADO y medido con receptor independiente (radio falsa).** Commit del fork: `48d1011` (`NB-IoT en banda: aplicar la rotación de fase de TS 36.211 10.2.8`), 1 archivo, +48.

> Fork: <https://github.com/franco0209/oai-nbiot> sobre OAI `develop-nb-iot` `677bbab`. Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**.

## Qué exige
En modo in-band con el mismo PCI que la celda LTE, la estación base rota la fase de cada elemento de recurso NB-IoT del símbolo l′ en θ = 2π·f_NB·T_s·Σ_{i=0..l′}(N + N_CP,i), donde f_NB es la distancia del centro de la portadora LTE al centro del PRB NB-IoT (TS 36.211 §10.2.8). El terminal deshace esa rotación; si la estación no la aplica, el terminal ve un error de fase que crece símbolo a símbolo.

## Estado en `677bbab`
- OAI no aplica ninguna rotación al enlace descendente NB-IoT [Leído].
- **Consecuencia [Medido]:** srsRAN ve el enlace descendente desplazado unos 500 Hz. Sin compensar ese desplazamiento solo decodifica el MIB ([C-24](../../CLAIMS.md), [C-27](../../CLAIMS.md)).

## Qué se cambió
| Archivo | Cambio |
|---|---|
| `phy_procedures_lte_eNb_NB_IoT.c` | `nbiot_inband_rotation()`: tras generar la subtrama, rota las 12 subportadoras del PRB del ancla en cada uno de sus 14 símbolos, contando desde la última subtrama par (l′ = 0..27). Calcula f_NB·T_s = k_c/N, así que no depende de la frecuencia de muestreo. Usa la misma primera subportadora que los generadores de NPSS/NSSS/NPBCH |

Solo prefijo cíclico normal; no hay NPRS que excluir.

## Pruebas
- **Receptor independiente [Medido, según el mensaje del commit]:** `npdsch_ue` (srsRAN 4G 23.11) decodifica MIB, SIB1 y SIB2 de la captura **sin compensar la frecuencia**.

## Sin verificar
- Al aire con el USRP y con un módulo real.
- [C-27](../../CLAIMS.md) sigue registrado como «sin corregir» en `CLAIMS.md`: hay que volver a medir con la imagen `campo-4aeb77c` y actualizarlo.
