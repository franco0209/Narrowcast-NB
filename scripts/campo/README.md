# Scripts de la prueba de campo (USRP real + módulo NB-IoT)

Preparación, reglas de emisión y resultados: [`docs/campo.md`](../../docs/campo.md). Todo se ejecuta desde la raíz del repo y deja sus resultados en `data/campo/` (fuera de Git).

## Lo habitual

```bash
scripts/campo/imagen.sh --verificar                              # imagen ya cargada o compilada según docs/campo.md
export OAI_IMAGE=$(scripts/campo/imagen.sh --nombre)
sudo scripts/campo/ajustes-host.sh                               # una vez por arranque del equipo
export MPREMOTE=~/.venv-esp/bin/mpremote                         # ver firmware/t-sim7000g-micropython
scripts/campo/prueba-completa.sh --nbiot --ensayo                # prepara y comprueba TODO sin emitir
scripts/campo/prueba-completa.sh --nbiot "descripción"           # lo mismo y además emite (sesión completa)
```

## Qué te dicen los scripts
- Usa `scripts/campo/imagen.sh` para compilar el fork si falta la imagen ya preparada.
- `prueba-completa.sh` empieza con un bloque **«Parámetros de esta ejecución»** (ensayo o emisión real, banda, frecuencias, ganancia, red, duración máxima, quién autoriza, equipos e imagen de OAI).
- `verificar.sh` da `PASS`/`FAIL` por pieza y, en cada fallo, cómo corregirlo.
- `modem.sh info` añade una **interpretación** en lenguaje llano (SIM, radio, registro, celda y señal).
- `sesion.sh` anota los parámetros en `hitos.txt` y guarda los contadores de la tarjeta de red hacia el USRP antes y después (`red_antes.txt`, `red_despues.txt`).
- `sesion.sh` indica avances en vivo y ejecuta `analizar.sh` al salir. El informe breve `diagnostico.txt` y `diagnostico.json` contienen campos seleccionados. Los detalles privados quedan en `resumen.md` y `s1ap.txt`.
- Si falla la preparación, consulta el `previo-*.log` recién creado. El registro puede contener datos privados.

## Cada script

| Script | Emite | Qué hace |
|---|---|---|
| `ajustes-host.sh` | No | (sudo) procesador en *performance*, búferes de red de 32 MB, sin estados de reposo profundos, ModemManager detenido, permiso sobre `/dev/ttyACM*`. Se pierde al reiniciar |
| `modem.sh` | Solo `radio-on` | Módulo T-SIM7000G: `grabar` (MicroPython + `at.py`), `encender`, `info`, `preparar` (NB-IoT, banda 8, radio apagada), `radio-on`, `radio-off`, `at "AT+…"` |
| `verificar.sh` | No | Comprobación previa: equipo, USRP y su FPGA, plan RF (`rf-check.sh`), módulo, MME con la red del plan, SIM en el HSS, contenedor del eNB. Sale con el número de fallos |
| `barrido.sh` | No (solo recepción) | Barrido del par bajada/subida del plan con el USRP. Sale con 0 si está libre y con 3 si no |
| `preparar-red.sh [--nbiot]` | No | Genera `data/campo/mme.yaml` con la red PLMN del plan y, con `--nbiot`, las funciones del fork activadas |
| `sesion.sh "desc"` | **Sí** | Barrido previo, emisión con `rf-run.sh` (corte y registro), radio del módem solo mientras emite el eNB, vigía que detiene el eNB si OAI aborta, comprobación de apagado. Captura S1AP, S6a y S11 |
| `analizar.sh [sesión]` | No | `resumen.md` de una sesión: hitos, por qué terminó OAI, estados del módem, MME y la captura decodificada (qué pidió el módulo en el Attach: CP-CIoT, UP-CIoT, S1-U data, PSM, eDRX; y qué concedió la red) |
| `prueba-completa.sh` | **Sí** (no con `--ensayo`) | Todo lo anterior en orden; al terminar restaura el MME del lab |

## Qué queda en cada sesión (`data/campo/sesion-AAAAMMDD-HHMMSS/`)
`hitos.txt` (cronología), `barrido.txt`, `enb.log` (OAI), `mme.log`, `modem.log` (estado del módem cada ~5 s), `captura.pcap` y `resumen.md`. Las emisiones también quedan en `data/logs/rf-sessions.csv`.

## Lecciones de las primeras sesiones (2026-12-10)
- Sin `SYS_NICE` OAI aborta al fijar prioridades (ya está en `compose.yaml`).
- Tras abortar, OAI puede quedar **colgado** con el USRP abierto: el vigía de `sesion.sh` lo detiene.
- **ModemManager** ocupa el puerto del módulo. **El cable USB** puede ser solo de carga.
- En el SIM7000G, el modo avión (`AT+CFUN=4`) también apaga la SIM: la IMSI solo se lee con la radio encendida. Para comprobarla sin emitir, pásala con `SIM_IMSI=…`.
