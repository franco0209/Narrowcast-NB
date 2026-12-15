# O6 — Acceso aleatorio: del preámbulo NPRACH al RAR

**Estado: IMPLEMENTADO; sin verificar con un terminal.** Cinco commits del fork, todos del 2026-12-13:

| Commit | Qué |
|---|---|
| `ed32295` | NPRACH: detectar el preámbulo por correlación, según lo anunciado en SIB2 |
| `783a2da` | Declarar nivel de cobertura 0 y usar un MCS decodificable |
| `d4133e8` | RAR: mismas repeticiones en MAC, PHY y DCI; NPDSCH en n+5 |
| `3a50ad0` | MAC: detectar que no hay hueco para el RAR y corregir la tabla de retardos |
| `efe3e3d` | Reciclar la plantilla más antigua si las 50 están ocupadas |

> Fork: <https://github.com/franco0209/oai-nbiot> sobre OAI `develop-nb-iot` `677bbab`. Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**.

## Qué exige
1. **Preámbulo (TS 36.211 §10.1.6):** el NPRACH es un tono que salta entre subportadoras siguiendo un patrón fijo; el eNB lo busca en los recursos e instantes que anuncia SIB2.
2. **Nivel de cobertura:** el terminal elige el nivel comparando su RSRP con los umbrales de SIB2; sin umbrales, usa el nivel 0.
3. **RAR (TS 36.213 §16.6 y §16.4.1):** el DCI N1 del RAR va en el espacio de búsqueda Type2 con Rmax anunciado en SIB2; el campo de repeticiones del DCI y el retardo k0 (Tabla 16.4.1-1) le dicen al terminal dónde empieza el NPDSCH, que no puede empezar antes de n+5.

## Estado en `677bbab` [Leído]
| Problema | Efecto |
|---|---|
| El detector comparaba la energía de dos trozos de una trama par | Lo disparaba cualquier emisión, exigía señal muy fuerte y solo estimaba la subportadora |
| `nrach_ce_level = 2` fijo | Un terminal en cobertura 0 nunca recibía la respuesta prevista para él |
| MCS 13 para cobertura 0 | Según el commit, no decodificable in-band [Inferencia del commit] |
| PHY con Rmax = 4 fijo, MAC con Rmax de SIB2, DCI con `DCIRep = 2` (Rmax/2) | El terminal buscaba el NPDSCH del RAR en otra subtrama |
| NPDSCH del RAR en n+4 | Antes del mínimo n+5 |
| `if (-1 == msg2_i_delay)` | Nunca era cierto: se seguía sin recurso |
| `get_scheduling_delay()` devolvía 64, 128 y 256 para los índices 5–7 | La tabla dice 32, 64 y 128 |
| Las 50 plantillas de acceso solo se liberaban al completar Msg4 | Tras 50 intentos fallidos el eNB dejaba de contestar |

## Qué se cambió
| Archivo | Cambio |
|---|---|
| `nprach_NB_IoT.c`, `phy_procedures_lte_eNb.c` (`ed32295`) | Filtra el PRB del ancla, sigue los cuatro saltos de §10.1.6 y compara con las subportadoras vecinas; usa el instante de SIB2 y corre en el hilo de recepción |
| `phy_procedures_lte_eNb.c`, `eNB_scheduler_dlsch_NB_IoT.c` (`783a2da`) | Nivel de cobertura 0; MCS 4 en cobertura 0 |
| `dci_tools_NB_IoT.c`, `config_NB_IoT.c`, `eNB_scheduler_RA_NB_IoT.c` (`d4133e8`) | La PHY toma Rmax de SIB2 (`nbiot_ra_npdcch_rmax`); `DCIRep = 0` y r = Rmax/8; `I_delay = 0`; NPDSCH en n+5 |
| `eNB_scheduler_RA_NB_IoT.c`, `schedule_tool_NB_IoT.c` (`3a50ad0`) | Falla si ninguno de los 8 retardos tiene hueco; tabla `1<<I_delay` |
| `eNB_scheduler_RA_NB_IoT.c` (`efe3e3d`) | Si no hay plantilla libre, recicla la más antigua y la saca de la lista de Msg2/3/4 donde esté |

## Pruebas
- No hay prueba documentada en el fork para O6. El laboratorio con radio falsa simula el acceso aleatorio y no ejercita el detector NPRACH real [Leído, `lab/oai-fakerf/`].

## Sin verificar
- **Todo O6 con un terminal real o con un emulador de UE que transmita NPRACH.**
- No se estima el avance temporal (TA) del preámbulo: el RAR lleva un TA sin medir.
- Siguen sin corregir el RNTI temporal fijo `0x0101` y que solo se acepten los formatos de Msg3 de «current test» ([hallazgos](../../docker/oai-nbiot/README.md)).
