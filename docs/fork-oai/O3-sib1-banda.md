# O3 — SIB1-NB: banda configurada y MIB/SIB1 con la configuración real

**Estado: IMPLEMENTADO y medido en banda base y con receptor independiente.** Commits del fork: `8a19fb9` (banda), `954647d` (unificar MIB y SIB1 con la configuración de la portadora), `66ecf27` y `4aeb77c` (pruebas).

> Fork: <https://github.com/franco0209/oai-nbiot> sobre OAI `develop-nb-iot` `677bbab`. Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**.

## Qué exige
El SIB1-NB anuncia la banda (`freqBandIndicator`), la PLMN, el TAC y la identidad de celda (TS 36.331). Un terminal que busca en la banda 8 descarta una celda que dice estar en la 28. El H-SFN cambia los bits altos que viajan en SIB1, así que SIB1 debe regenerarse cuando cambian.

## Estado en `677bbab`
- La salida periódica (`output_handler_NB_IoT.c`) llamaba a `get_NB_IoT_SIB1(0,0,carrier,208,93,1,3584,28,2,…)`: **MCC 208, MNC 93, TAC 1, celda 3584 y banda 28 fijos**, ignorando el `.conf` [Leído].
- El MIB periódico se generaba con `N_RB_DL = 1`, así que O2 dependía de que la llamada de inicio llegara antes [Leído].
- Los tamaños de MIB y SIB1 se leían de variables globales del portador 0 sin comprobar que la codificación hubiera funcionado [Leído].
- **[Medido]** El SIB1-NB transmitido anunciaba banda 28 con la celda en banda 8 ([C-13](../../CLAIMS.md)).

## Qué se cambió
| Archivo | Cambio |
|---|---|
| `asn1_msg_NB_IoT.c` (`8a19fb9`) | Guarda la banda del `.conf` y la usa en lugar del 28 de la llamada |
| `rrc_eNB.c`, `output_handler_NB_IoT.c` (`954647d`) | `get_NB_IoT_MIB(cc, frame, hsfn, &size)` y `get_NB_IoT_SIB1(mod, cc, hsfn, &size)` usan la configuración de RRC de la portadora. SIB1 se regenera solo cuando cambian los 8 bits altos del H-SFN. Tamaño devuelto por la llamada y comprobado (≤ 32 bytes) |
| `asn1_msg_NB_IoT.c` (`954647d`) | Se elimina `do_SIB1_NB_IoT_x()` y los valores fijos duplicados (−282 líneas) |
| `tests/narrowcast/` (`66ecf27`, `4aeb77c`) | `run.py` (funciones reales contra codificadores simulados) y `sib1.c` (bytes de SIB1 contra el ASN.1 de OAI) |

## Pruebas
- **Banda base con radio falsa [Medido]:** banda 8 en el SIB1 transmitido.
- **`narrowcast_sib1` [Medido al construir la imagen]:** TAC, identidad de celda, banda, bits altos del H-SFN y MNC 07 y 007, con dos configuraciones.
- **Receptor independiente [Medido]:** srsRAN 23.11 decodifica MIB, SIB1 y SIB2 de la captura ([C-24](../../CLAIMS.md)).

## Sin verificar
- Al aire con un módulo real.
- Que el módulo acepte la PLMN de prueba usada en campo (en la captura de C-24 la red se cambió a 001/01 porque el MME local rechaza 999/70).
