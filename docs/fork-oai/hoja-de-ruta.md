# Hoja de ruta del fork de OAI

Fecha: 2026-12-14. Fork: <https://github.com/franco0209/oai-nbiot> (`main` = `4aeb77c`, base `develop-nb-iot` `677bbab`).
Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**.

Lo hecho está en el [índice](README.md). Aquí: qué falta, por qué y en qué orden.

## 1. Probar al aire (prioridad)
Ninguna corrección O1–O7 se ha transmitido con el USRP hacia un módulo. Es el paso que decide si el resto importa ([C-22](../../CLAIMS.md)).
1. Línea base sin eNB y módulo reiniciado; ordenar `modem.log` (pendiente de la sesión 6, [C-21](../../CLAIMS.md)).
2. Sesión con `campo-4aeb77c`: ¿el módulo sincroniza (NPSS/NSSS), lee MIB y SIB1 (banda 8) y envía NPRACH?
3. Si envía NPRACH: ¿lo detecta O6 y el módulo recibe el RAR?

## 2. Volver a medir y actualizar `CLAIMS.md`
- **C-27** (fase in-band) figura «sin corregir»; O5 lo corrige según el commit. Repetir C-24 con la imagen `campo-4aeb77c` **sin compensar** y actualizar C-24 y C-27.
- Contrastar la Tabla 16.0-1 (O2) con el PDF de TS 36.213.

## 3. Huecos conocidos sin corregir
| Hueco | Base | Dificultad |
|---|---|---|
| Sin estimación de avance temporal en NPRACH (O6) | Leído | Media |
| RNTI temporal fijo `0x0101`; solo formatos de Msg3 de «current test» | Leído y observado | Media |
| Paging: manejador S1AP vacío y RRC «not yet implemented» | Leído ([C-16](../../CLAIMS.md)) | Media hasta RRC; alta en MAC/PHY (ver fase D en [Open5GS](../fork-open5gs/hoja-de-ruta.md)) |
| Se anuncia in-band mismo PCI pero no se transmiten CRS ni señales LTE | Medido en banda base; efecto en el módulo sin verificar ([C-26](../../CLAIMS.md)) | Media: pasar a *standalone* o *guard-band*, o transmitir CRS |
| SIGSEGV si se inyecta RRC antes de ~40 s | Observado ([C-17](../../CLAIMS.md)) | Baja prioridad (solo laboratorio) |
| Causa de las lecturas cortas del X300 | Sin identificar (O7 solo la contiene) | Incierta |

## 4. Fuera de alcance
eDRX en el eNB (S1AP R13), UP-CIoT, CP-CIoT del lado de la radio (OAI solo reenvía NAS; ver fase B en [Open5GS](../fork-open5gs/hoja-de-ruta.md)).
