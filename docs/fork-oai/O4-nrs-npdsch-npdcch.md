# O4 — NPDSCH/NPDCCH: no escribir datos sobre las señales de referencia

**Estado: IMPLEMENTADO y medido con ruido simulado.** Commit del fork: `6dc945c` (`NPDSCH/NPDCCH: no escribir datos sobre las señales de referencia`), 2 archivos, +4 −8.

> Fork: <https://github.com/franco0209/oai-nbiot> sobre OAI `develop-nb-iot` `677bbab`. Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**.

## Qué exige
NPDSCH y NPDCCH se mapean solo en los elementos de recurso que no ocupan las señales de referencia NB-IoT (NRS) (TS 36.211). En cada subtrama las NRS están en los dos últimos símbolos de cada ranura (4, 6, 11 y 13 con el conteo de OAI); en los demás símbolos los datos ocupan las 12 subportadoras.

## Estado en `677bbab`
- `dci_modulation_NB_IoT()` y `dlsch_modulation_NB_IoT()` activaban `pilot_shift = 1` en el símbolo 4 y **nunca lo volvían a cero** [Leído].
- **Consecuencia [Medido]:** en los símbolos 5, 7 y 12 los datos se escribían donde van las NRS.

## Qué se cambió
| Archivo | Cambio |
|---|---|
| `dci_NB_IoT.c`, `dlsch_modulation_NB_IoT.c` | `pilot_shift = (l==4 \|\| l==6 \|\| l==11 \|\| l==13)` en cada símbolo |

## Pruebas
- **Receptor independiente con ruido [Medido]:** con la fase corregida (O5) y ruido blanco (SNR −6 dB a 1,92 Msps), el SIB2 falla 3 de 3 veces sin el cambio y ninguna con él ([C-25](../../CLAIMS.md)). Con señal limpia el receptor decodifica en ambos casos.

## Sin verificar
- Solo 3 semillas, un receptor y ruido blanco; sin desvanecimiento ni desfase de reloj.
- Al aire con un módulo real.
