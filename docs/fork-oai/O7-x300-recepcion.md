# O7 — X300: lectura RX completa y parada limpia

**Estado: IMPLEMENTADO y probado con un flujo UHD simulado.** Commit del fork: `9db4e0d` (`X300: completar bloques RX contiguos y detener el procesamiento ante errores de radio`), 5 archivos, +154 −18.

> Fork: <https://github.com/franco0209/oai-nbiot> sobre OAI `develop-nb-iot` `677bbab`. Etiquetas: **[Leído]** · **[Medido]** · **[Inferencia]** · **[Sin verificar]**.

## Qué exige
No es un requisito 3GPP sino operativo: el eNB debe mantenerse en el aire con el USRP X300 durante una sesión de campo completa, y si la radio falla debe detenerse y dejar constancia, no seguir transmitiendo con muestras incompletas.

## Estado en `677bbab` [Leído]
- `trx_usrp_read()` hacía un único `recv()` sin reintento; si UHD entregaba menos muestras de las pedidas, OAI registraba el error y seguía, y más adelante abortaba.
- Tras `exit_fun()` los hilos de la radio seguían una iteración más y el proceso salía con código 0 aunque hubiera fallado.
- **[Medido]** Solo 1 de 6 sesiones en la PC de laboratorio llegó a 300 s en el aire ([C-20](../../CLAIMS.md)).

## Qué se cambió
| Archivo | Cambio |
|---|---|
| `x300_rx.hpp` (nuevo) | `oai::read_x300()`: completa el bloque pedido con lecturas contiguas y comprueba que las marcas de tiempo sean consecutivas; devuelve cuántas muestras leyó y el error |
| `usrp_lib.cpp` | Usa `read_x300()`, registra el detalle del error (marcas de tiempo y código UHD) y cuenta las muestras realmente recibidas |
| `lte-enb.c` | Una lectura corta detiene el procesamiento en el acto; los hilos salen si `oai_exit` |
| `lte-softmodem.c` | Sale con `EXIT_FAILURE` si hubo un fallo |
| `tests/narrowcast/x300.cpp` | Prueba de `read_x300()` con un flujo UHD simulado |

## Pruebas
- **`x300.cpp` [Medido al construir la imagen]:** bloques partidos, discontinuidades y errores del flujo simulado.

## Sin verificar
- **Con el X300 real.** La causa de las lecturas cortas sigue sin identificarse: el cambio hace que OAI las sobrelleve o se detenga limpio, no las elimina.
