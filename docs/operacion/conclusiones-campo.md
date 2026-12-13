# Conclusiones de la prueba de campo (USRP X300 + LilyGO T-SIM7000G)

Este documento resume lo aprendido en las 11 sesiones con radio real (2026-12-10). La tabla de sesiones y la forma de repetirlas están en [`prueba-de-campo.md`](prueba-de-campo.md). Aquí solo van las conclusiones y el plan.

## 1. Resumen

> **Revisión del 2026-12-12.** Las 11 sesiones transmitieron un SIB1-NB con banda 28 y un MIB-NB sin corregir ([parches](../oai-patches.md)), y la sesión 6 registró `CSQ 24` en parte de los sondeos. «El módulo nunca detectó la celda» **no está demostrado**, y no se puede atribuir el fallo solo a la plataforma de radio hasta repetir con los parches.

**El núcleo funciona; lo que falla es la parte de radio.** El MME del fork reconoce la celda como NB-IoT en todas las sesiones. Ninguna sesión consiguió que el módulo viera la celda. Las razones probables son dos:
- **OAI no se mantiene en el aire.** Se cae por falta de muestras en el enlace con el X300.
- **No sabemos si sale señal útil.** Nunca se midió el espectro durante una sesión.

## 2. Lo que quedó demostrado

| Pieza | Evidencia |
|---|---|
| Núcleo con el fork NB-IoT | En todas las sesiones, S1 Setup a los 3 s y `eNB-S1[…] ENB_ID[3584] marked NB-IoT`: la mejora del fork (R1) se ve en campo |
| SIM y abonado | `+CPIN: READY`; el IMSI 99970… se lee; el abonado está en el HSS; la red 999/70 coincide en la SIM, el MME y el eNB |
| Módem | Solo NB-IoT y banda 8. Sin celda alterna entre buscar (`+CEREG: 2,2`) y esperar (`2,0`), con `CSQ 99`, salvo la sesión 6, que además dio `CSQ 24` |
| Señales NB-IoT en el código de OAI | La NPSS (`primary_synch_NB_IoT.h`) coincide con la Zadoff-Chu de raíz 5 y el código de cobertura de TS 36.211. Va en la subtrama 5, símbolos 3 a 13, PRB 22 |
| Posición del ancla | Con 25 PRB, el PRB 22 cae a +1807,5 kHz de la portadora: 7,5 kHz respecto de la rejilla de 100 kHz, un valor permitido. Con 50 PRB quedaría fuera de la rejilla (ver [modificaciones §6.1](../oai-patches.md)) |
| Procedimiento seguro | 11 sesiones con barrido previo libre, plan validado, corte por tiempo, registro, vigía y apagado garantizado. Ninguna quedó colgada |

## 3. Lo que falla

### 3.1 OAI no se mantiene en el aire

| | Laptop (sesiones 1–5) | PC de laboratorio (sesiones 6–11) |
|---|---|---|
| Duración | Segundos | 300 s en la 6; después 9, 170, 11, 10 y 84 s |
| Síntoma | Muestras de TX tardías (`L`) y luego `rx_rf: Asked for 7680 samples, got N` | El mismo |

Lo que se descartó:
- **El parche del MIB-NB.** En la sesión 11 la imagen anterior también se cayó.
- Falta de núcleos: la PC tiene 24, con gobernador *performance* y estados de reposo desactivados. **No descarta** problemas de planificación (p. ej. núcleos de distinto tipo).
- **El ancho de banda.** Ya se usa el mínimo que admite OAI con NB-IoT in-band, 5 MHz (7,68 MS/s).

**Hipótesis: el enlace de red con el X300.** La PC usa una **Realtek RTL8168h** (`r8169`) con anillos de solo 256 descriptores, que no se pueden ampliar. Con UHD 3.15 y el X300 por 1 GbE, OAI no fija el tamaño de trama (`usrp_lib.cpp`), así que se usa la trama estándar de unos 1,5 kB. Eso son unos 20 000 paquetes por segundo en cada sentido.

**Aún no está demostrado.** En la laptop, una captura solo de recepción a la misma tasa no perdió muestras. Hay que confirmarlo con los contadores de la tarjeta: ver §5.1.

### 3.2 El módulo no llegó a registrarse

Pasó incluso en la sesión 6 (300 s en el aire) y con la ganancia en 15 y 25 dB. Explicaciones posibles, que con lo medido **no se pueden distinguir** (además de los errores de SIB1/MIB ya corregidos):
1. **No sale señal útil al aire:** potencia real desconocida, la antena en otro puerto, la señal a otra frecuencia.
2. **Las muestras tardías deforman la señal.** Aunque OAI siga vivo, la señal sale con huecos y el módulo no completa la sincronización.
3. **Otro error de la capa física de OAI.** La rama `develop-nb-iot` es experimental, de 2020, y no hay constancia pública de que funcione con un módulo comercial.

## 4. Qué significa para el artículo

El aporte principal está validado:
- **el fork del MME (R1 a R9)**, con el banco de conformidad;
- **su efecto en campo:** el núcleo identifica la celda como NB-IoT.

La conexión de un módulo comercial a través de OAI queda **pendiente**: hay que repetir con los parches antes de declararla una limitación. Antes de la sesión, reiniciar el módulo (`scripts/campo/modem.sh at "AT+CFUN=1,1"`) y confirmar que sin eNB queda buscando (`2,2`, `CSQ 99`).

## 5. Siguientes pasos

### 5.1 Confirmar que la tarjeta de red pierde paquetes (sin emitir y en la próxima sesión)

```bash
ethtool -S enp109s0 | grep -iE "drop|miss|err|fifo" > /tmp/antes.txt
# … una sesión …
ethtool -S enp109s0 | grep -iE "drop|miss|err|fifo" | diff /tmp/antes.txt - 
```

- **Si suben `rx_missed` o `rx_fifo`**, la tarjeta pierde paquetes y la sospecha queda confirmada.
- **Si no suben**, el cuello de botella está en el planificador del sistema, y conviene empezar por las mejoras de §5.3.

### 5.2 Medir el espectro (prioridad 1)

Durante una sesión, con un equipo distinto del X300 (RTL-SDR, HackRF, analizador o un segundo USRP), deberían verse:
- la **portadora NB-IoT, de unos 180 kHz, centrada en 931,8075 MHz** (portadora LTE de 930 MHz más 1807,5 kHz, PRB 22 de 25);
- la NPSS repitiéndose cada 10 ms (subtrama 5).

Ojo: OAI solo transmite el PRB del ancla, no la portadora LTE completa. Lo que se ve es un bloque estrecho, no 5 MHz.

Cómo leer el resultado:

| Se ve | Conclusión |
|---|---|
| Nada | Potencia, puerto o cableado: revisar que la antena esté en el puerto TX/RX de la tarjeta A |
| Bloque en 931,8 MHz, estable | La señal sale. El problema está en la sincronización o en la capa física de OAI |
| Bloque que aparece y desaparece | Las muestras tardías cortan la señal: atacar primero §3.1 |
| Bloque en otra frecuencia | Error de frecuencia o de posición del PRB |

### 5.3 Mejoras sin cambiar la tarjeta de red

Ordenadas de menor a mayor esfuerzo:

1. **Ajustes del enlace y del sistema** (minutos, reversibles):
   - Desactivar el ahorro de energía del enlace: `ethtool --set-eee enp109s0 eee off`.
   - Probar la moderación de interrupciones (`ethtool -C`).
   - Fijar la interrupción de `enp109s0` a un núcleo dedicado y detener `irqbalance` durante la sesión.
   - Apagar el Wi-Fi.
2. **Kernel de baja latencia** (`linux-lowlatency` de Ubuntu; se instala y se elige al arrancar). Es lo que recomiendan OAI y Ettus para tiempo real sin hardware nuevo.
3. **Aislar núcleos para OAI** (`isolcpus` en el arranque y `taskset` para el eNB). Con 24 núcleos sobran.
4. **Un USRP por USB (B200/B210)**, si hay alguno en el laboratorio. Elimina la tarjeta de red. Es el equipo con el que se desarrolló la rama `develop-nb-iot`, y `usrp_lib.cpp` ya lo detecta primero.
5. **Bajar la tasa de muestras modificando OAI.** Por ejemplo, NB-IoT *standalone* con 1,92 MS/s, cuatro veces menos tráfico. Exige cambiar el PRB fijo de la capa física, el modo del MIB y el mapeo de recursos, y validarlo. Es trabajo de días, con riesgo. Solo si lo anterior no basta.

Cambiar a una tarjeta Intel de 1 GbE o a 10 GbE con la imagen XG del X300 sería lo más directo, pero hoy no es viable.
