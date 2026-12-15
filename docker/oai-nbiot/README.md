# Cambios en OpenAirInterface

Fuente de datos: `docker/oai-nbiot/`. Rama `develop-nb-iot`, commit fijado en su `Dockerfile`. Open5GS no lleva parches aquí: sus cambios están en el [fork](../../docs/fork-open5gs/README.md).

> El laboratorio y el campo usan ahora el **[fork de OAI](../../docs/fork-oai/README.md)** (`campo-4aeb77c`, `Dockerfile.campo`), que integra estas correcciones y otras (fase in-band, acceso aleatorio, X300). Los scripts de parche de esta página construyen la imagen base `narrowcast-nb/oai-nbiot:local`.

## Imagen de producción

| # | Causa | Corrección | Script | Verificación |
|---|---|---|---|---|
| 1 | El decodificador S1AP R10.5 descarta el `Initial Context Setup Request` si trae el IE 192 (Masked-IMEISV), que Open5GS añade siempre que hay IMEISV | `return -1` → `break` en `s1ap_decoder.c` (generado) | `patch-s1ap.py` | Laboratorio: sin ella el registro no termina; con ella sí |
| 2 | El MIB-NB anunciaba `eutra-CRS-SequenceInfo = 8` fijo, que no corresponde al PRB 22 en 25 PRB | Se calcula según TS 36.213 Tabla 16.0-1 (26) | `patch-nbiot-mib.py` | **Solo tiene efecto junto con el 3** |
| 3 | `enb_app.c` no copiaba `N_RB_DL`, así que la corrección 2 caía en silencio al valor 8 | Copia `N_RB_DL` a la configuración de RRC | `patch-nbiot-sib1.py` | Banda base con radio falsa: 26 |
| 4 | El SIB1-NB anunciaba `freqBandIndicator = 28` fijo (`output_handler_NB_IoT.c:113`) | Usa la banda del `.conf` | `patch-nbiot-sib1.py` | Banda base: banda 8 |

Las correcciones 3 y 4 **no se han probado al aire**. Las sesiones de campo 1 a 11 se hicieron sin ellas, así que ninguna transmitió un MIB corregido ni una banda correcta.

Además, en la instalación se fija `protobuf-c` a `v1.3.3` (la versión actual exige C++17, que Ubuntu 16.04 no tiene). La tabla 16.0-1 se reconstruyó de memoria: falta contrastarla.

**NPDSCH y NPDCCH** (`patch-nbiot-nrs.py`): el desplazamiento de las señales de referencia se activaba en el símbolo 4 y no volvía a cero, así que en los símbolos 5, 7 y 12 se escribían datos sobre ellas. Con señal limpia un receptor decodifica igual; con ruido falla antes ([C-25](../../CLAIMS.md)). No se ha probado por radio.

**Fase in-band (corregida en el [fork](../../docs/fork-oai/O5-rotacion-fase-inband.md), no en estos scripts):** OAI no aplica la rotación por símbolo de TS 36.211 §10.2.8; un receptor la ve como un desfase de unos 500 Hz ([C-27](../../CLAIMS.md)).

## Ganchos del laboratorio (no entran en la imagen)
`lab/oai-fakerf/` añade radio falsa, simulación de acceso aleatorio, inyector NAS y relevo de datos.

## Hallazgos sin corregir

| Hallazgo | Base |
|---|---|
| Sin paging: manejador S1AP vacío (`s1ap_eNB_handlers.c:97`) y RRC «not yet implemented» (`rrc_eNB.c:6121`) | Leído |
| SIGSEGV si se inyecta RRC antes de ~40 s | Observado |
| La máquina de estados del MAC cuenta los accesos aleatorios, con RNTI temporal fijo `0x0101` | Leído y observado |
| Solo acepta los formatos de Msg3 de «current test» | Observado |
| La lectura del X300 es un único `recv()` sin reintento (`usrp_lib.cpp`); OAI aborta ante una lectura corta. La causa de las lecturas cortas no está identificada | Leído |
| Se declara *in-band same PCI* pero solo transmite el PRB 22 (sin señales de referencia LTE) | Medido en banda base; efecto sin verificar |
| Acepta una conexión solo NAS (la que usaría CP-CIoT), n = 1 | Observado |
