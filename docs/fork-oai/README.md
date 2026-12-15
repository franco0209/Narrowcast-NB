# Fork de OAI para NB-IoT: correcciones

La rama `develop-nb-iot` de OpenAirInterface (commit `677bbab`) trae un eNB NB-IoT incompleto: anuncia en MIB y SIB1 valores fijos que no corresponden a la celda configurada, escribe datos sobre sus propias señales de referencia, omite la rotación de fase in-band y su acceso aleatorio no puede terminar con un terminal real. Para las pruebas de campo se corrige en un fork, **un commit por corrección**. Este directorio documenta cada una: qué exige la especificación, cómo estaba el código, qué se cambió y cómo se probó.

> Fork: <https://github.com/franco0209/oai-nbiot>, rama `main`. Importa `develop-nb-iot` @ `677bbab27b0d1d3ca0ad54e7c32748dc64a0a690` (<https://gitlab.eurecom.fr/oai/openairinterface5g.git>) sin historial. Licencia: OAI Public License V1.0; cada archivo modificado lo indica en su cabecera (`README_NARROWCAST.md`).
> Versión usada en campo y en el laboratorio: **`4aeb77c`** (imagen `narrowcast-nb/oai-nbiot:campo-4aeb77c`, construida con [`docker/oai-nbiot/Dockerfile.campo`](../../docker/oai-nbiot/Dockerfile.campo)).
> Etiquetas: **[Leído]** visto en el código o en la especificación · **[Medido]** visto en una prueba · **[Inferencia]** · **[Sin verificar]**.

## Estado

| Corr. | Qué | Especificación | Estado | Documento |
|---|---|---|---|---|
| O1 | S1AP: no descartar el Initial Context Setup Request por el IE Masked-IMEISV | TS 36.413 (criticidad *ignore*) | **Medido en laboratorio** | [O1](O1-s1ap-masked-imeisv.md) |
| O2 | MIB-NB: `eutra-CRS-SequenceInfo` calculado y `N_RB_DL` llega a RRC | TS 36.213 Tabla 16.0-1 | **Medido en banda base (radio falsa)** | [O2](O2-mib-crs-sequenceinfo.md) |
| O3 | SIB1-NB: banda configurada; MIB y SIB1 generados con la configuración real de la portadora | TS 36.331 (SIB1-NB) | **Medido en banda base y con receptor independiente** | [O3](O3-sib1-banda.md) |
| O4 | NPDSCH/NPDCCH: no escribir datos sobre las señales de referencia (NRS) | TS 36.211 (mapeo de NRS) | **Medido con ruido simulado** | [O4](O4-nrs-npdsch-npdcch.md) |
| O5 | Rotación de fase in-band | TS 36.211 §10.2.8 | **Medido con receptor independiente (radio falsa)** | [O5](O5-rotacion-fase-inband.md) |
| O6 | Acceso aleatorio: detección NPRACH, nivel de cobertura, MCS, repeticiones y tiempos del RAR, plantillas | TS 36.211 §10.1.6, TS 36.213 §16.4.1 y §16.6 | **Implementado; sin verificar con un terminal** | [O6](O6-acceso-aleatorio.md) |
| O7 | X300: lectura RX completa y parada limpia ante errores de radio | — (requisito operativo) | **Probado con flujo UHD simulado** | [O7](O7-x300-recepcion.md) |

Además: `protobuf-c` fijado a `v1.3.3` (`fec37aa`; la versión actual exige C++17, que Ubuntu 16.04 no tiene).

**Brecha principal:** ninguna corrección se ha probado **al aire con un módulo real**. Las sesiones de campo 1 a 11 se hicieron sin ellas ([campo](../campo.md)). Que un módulo comercial se registre contra OAI + el fork de Open5GS sigue sin probar ([C-22](../../CLAIMS.md)).

## Próximos pasos
Qué falta y por qué (paging, avance temporal, señales LTE in-band, prueba al aire): [hoja-de-ruta.md](hoja-de-ruta.md).

## Alcance
Dentro: lo que el eNB transmite (MIB, SIB1, NPDSCH/NPDCCH, fase), el acceso aleatorio hasta el RAR y la estabilidad con el X300. **Fuera:** paging, eDRX, CP-CIoT en el eNB, S1AP Release 13 y el núcleo (ver [fork de Open5GS](../fork-open5gs/README.md)).

## Cómo se comprueba cada corrección
- **Pruebas sin radio del fork** (`tests/narrowcast/run.py`): compilan las funciones reales de MIB/SIB1 contra codificadores simulados y el lector X300 contra un flujo UHD simulado. `narrowcast_sib1` contrasta los bytes de SIB1 con el codificador y decodificador ASN.1 de OAI (TAC, celda, banda, H-SFN, MNC de 2 y 3 dígitos). Ambas se ejecutan al construir la imagen de campo.
- **Laboratorio con radio falsa** ([`lab/oai-fakerf/`](../../lab/oai-fakerf/README.md)): el eNB real registra un nodo contra el núcleo; se captura la banda base que transmite.
- **Receptor independiente**: `npdsch_ue` de srsRAN 4G 23.11 decodifica la captura de la radio falsa ([C-24](../../CLAIMS.md)).

## Límites generales
- La radio falsa no reproduce el canal, la sincronización ni el oscilador de un módulo real.
- El receptor independiente es uno solo (srsRAN); no equivale a un módulo comercial.
- La tabla 16.0-1 de O2 se reconstruyó de memoria: falta contrastarla con el PDF.
