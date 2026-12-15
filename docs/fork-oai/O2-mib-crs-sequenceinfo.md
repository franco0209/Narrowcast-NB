# O2 — MIB-NB: `eutra-CRS-SequenceInfo` según la celda

**Estado: IMPLEMENTADO y medido en banda base (radio falsa).** Commits del fork: `2ddab4c` (`MIB-NB: calcular eutra-CRS-SequenceInfo (TS 36.213 Tabla 16.0-1)`) y la parte de `N_RB_DL` de `8a19fb9`.

> Fork: <https://github.com/franco0209/oai-nbiot> sobre OAI `develop-nb-iot` `677bbab`. Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**.

## Qué exige
En modo in-band (mismo PCI) el MIB-NB indica con `eutra-CRS-SequenceInfo` en qué PRB de la portadora LTE está el ancla NB-IoT, para que el terminal sepa qué trozo de la secuencia CRS le corresponde (TS 36.213 Tabla 16.0-1, con n'_PRB = n_PRB − ⌊N_RB_DL/2⌋). Además, el ancla debe caer en la rejilla de 100 kHz: no todo PRB vale para cada ancho de banda.

## Estado en `677bbab`
- `do_MIB_NB_IoT()` escribía `eutra_CRS_SequenceInfo_r13 = 8` fijo, con el comentario `TODO: take into account RB_index of NB-IoT` [Leído].
- La capa física transmite el ancla en el PRB 22 (`RB_IoT_ID`). Con 25 PRB el valor correcto es **26**, no 8 [Leído].
- `config_mib_fapi_NB_IoT()` usaba `eutra_CRS_SequenceInfo` como índice de PRB, que no es lo mismo [Leído].
- `enb_app.c` no copiaba `N_RB_DL` a la configuración de RRC, así que cualquier cálculo que dependiera del ancho de banda veía 0 [Leído]. Por eso el primer parche del MIB del laboratorio no tenía efecto.

## Qué se cambió
| Archivo | Cambio |
|---|---|
| `asn1_msg_NB_IoT.c` | `nbiot_crs_seq_info()`: aplica la Tabla 16.0-1 al PRB 22 y al `N_RB_DL` de la configuración. Si el PRB no es un ancla válida para ese ancho, lo registra como error («ningún terminal encontrará la celda. Usar N_RB_DL=25») y conserva el 8 original |
| `config_NB_IoT.c` | `prb_index` = 22, el PRB del ancla, en vez del valor del MIB |
| `enb_app.c` (`8a19fb9`) | Copia `N_RB_DL` a `RRC_CONFIGURATION_REQ` |

En el laboratorio la celda pasó a 25 PRB, el único ancho de los usados con ancla NB-IoT válida en el PRB 22 (commit de Narrowcast-NB `8698c98`).

## Pruebas
- **Banda base con radio falsa [Medido]:** el MIB transmitido lleva `eutra-CRS-SequenceInfo = 26`.
- **Pruebas sin radio [Medido]:** `nbiot_crs_seq_info(25, 22) == 26` y `(50, 19) == 8` en `tests/narrowcast/run.py`.
- **Receptor independiente [Medido]:** srsRAN decodifica el MIB de la captura ([C-24](../../CLAIMS.md)).

## Sin verificar
- **La Tabla 16.0-1 se reconstruyó de memoria**: falta contrastarla con el PDF de TS 36.213.
- Al aire con un módulo real.
- El PRB del ancla sigue fijo en 22: no se lee de la configuración.
