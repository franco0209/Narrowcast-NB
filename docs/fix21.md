# Registro del SIM7000G con X300, 16 de diciembre de 2026

Prueba opcional de datos de subida desde Radio de campo en [UDP con CP2](udp-cp.md).

El módem informó `+CEREG: 2,1` y el MME registró `Attach complete`. Hubo dos registros con fix19 y otros dos al primer acceso con fix21 (sesiones 104601 y 105111, segundos 44 y 46). Las sesiones terminaron a los 120 s. Se probó un módem con RNTI fijo. La sesión 115330 desde el panel también confirmó el registro en el segundo 46 con la imagen recompilada. La sesión 121242 aportó el sexto registro y la [primera entrega física UDP con CP2](bitacoras/2026-12-16.md). Queda pendiente comprobar la continuidad tras el segundo acceso.

| Componente | Versión usada |
|---|---|
| eNB | [OAI 8bb4c94](https://github.com/franco0209/oai-nbiot/commit/8bb4c9461169e242f7a458b2ddf69d65eb4a1c74), fuentes de campo-fix21 |
| MME | [Open5GS 2061986](https://github.com/franco0209/open5gs-nbiot/commit/2061986c2083d711083c5f95551f9fce91d299e0), campo-cp1 |
| MME para UDP | [Open5GS 0efff7c](https://github.com/franco0209/open5gs-nbiot/commit/0efff7c8e84d2687b9a39de1c9a9e4d082e60434), campo-cp2 |
| PGW-C y PCRF | [Open5GS f290f6a](https://github.com/franco0209/open5gs-nbiot/commit/f290f6af3ba902b897d444b24429b187343dffe4), soporte de RAT 8 |
| HSS, SGW-C, SGW-U y PGW-U | Imagen local del laboratorio |

## Operación desde el panel de Radio

En labs abre [Radio de campo](http://127.0.0.1:8080/#radio). Desde otro equipo usa un túnel SSH hacia el puerto local 8080 de labs. Mantén el panel en la interfaz de bucle local porque controla Docker y el equipo físico.

1. En **Aplicar ajustes**, confirma el diálogo de Ubuntu en el escritorio de labs. El servicio del usuario usa PolicyKit y comprueba la IRQ efectiva y fair_server. Si no aparece el diálogo, revisa que haya una sesión gráfica con agente de autenticación. El navegador nunca recibe la contraseña.
2. **Aplicar núcleo** genera la configuración 999/70 y activa las imágenes de campo. Puede interrumpir conexiones. Si el panel ya confirma los tres servicios y el MME, puedes conservarlos.
3. Con el módulo alimentado y MicroPython instalado, **Preparar módem** configura B8 y comprueba CFUN 0. **Hacer barrido** recibe ambas frecuencias. Un resultado libre vale 120 segundos y se invalida al cambiar los ajustes.
4. Selecciona la conexión física real. Para cable indica la atenuación instalada. Para antena se requiere permiso escrito vigente. Revisa quién autoriza y confirma la sesión. El botón de inicio activa el módem y el eNB, repite los controles de campo y limita el eNB a 120 s. **Detener ahora** solicita la parada. Comprueba el cierre del eNB y CFUN 0 en Actividad.
5. En **Sesiones de campo**, despliega el diagnóstico para ver los hitos, CEREG, Attach complete, tiempo hasta el registro e IP cuando estén disponibles. Los datos de diferentes SIM en una misma sesión podrían confundirse. Este perfil está diseñado para una sola.

### Instalación del panel en otro equipo de laboratorio

Requiere el laboratorio base, las imágenes indicadas abajo, Linux con systemd de usuario y PolicyKit, Python con NumPy, acceso a Docker y mpremote en `~/.venv-esp/bin/mpremote`. El perfil de CPU, interfaz y puerto serie corresponde a labs. Desde la raíz de la copia que vaya a operar el equipo, con el núcleo ya activo, instala el servicio y levanta únicamente la interfaz.

```bash
scripts/campo/instalar-panel.sh
docker compose -f compose.yaml -f compose.usrp-red.yaml -f compose.fix21.yaml up -d --build --no-deps app
```

El servicio se inicia al entrar en la sesión de usuario. Tras actualizar el puente local reinicia `narrowcast-campo.service` con systemctl de usuario cuando no haya ninguna sesión de campo. El socket privado está en `.campo/`. El perfil de campo bloquea el arranque manual antiguo. El Compose básico conserva el modo manual de laboratorio. Mantén el perfil de campo al recrear la app.

## Recuperar el laboratorio sin emitir

Desde la raíz, prepara las dependencias del [README](../README.md) y el [módulo](../firmware/t-sim7000g-micropython/README.md). Restaura el archivo privado `.env` y el abonado del HSS o aprovisiona la SIM de laboratorio con su K y OPc. Conserva el estado de autenticación de la SIM. El panel antiguo de labs debe reconstruirse desde main antes de editar el plan en él.

```bash
mkdir -p data
cp -n config/oai/fix21.example.yaml data/rf-plan.yaml
scripts/campo/preparar-red.sh --nbiot
scripts/campo/fix21.sh
```

La plantilla empieza bloqueada. Comprueba el plan existente si ya había uno. En labs se pueden cargar las imágenes originales con `docker load -i bases.tar.gz` y `docker load -i imagenes.tar.gz` desde la copia privada. Para usar el binario original exporta `FIX21_IMAGE=narrowcast-nb/oai-nbiot:campo-fix21`. Para reconstruir desde Git con la base OAI :local disponible, usa estas órdenes en un entorno limpio.

```bash
scripts/campo/imagen.sh
docker compose -f compose.yaml -f compose.usrp-red.yaml -f compose.fix21.yaml build mme pgwc
```

Con los demás servicios del laboratorio activos, ejecuta `scripts/campo/fix21.sh --nucleo`. Regenera el MME 999/70 con eNB 0xe00, PSM y eDRX y aplica las imágenes a los tres servicios. Un `docker compose up` genérico puede sustituirlas. Para mantener el perfil usa los tres archivos anteriores en ese orden o define `COMPOSE_FILE=compose.yaml:compose.usrp-red.yaml:compose.fix21.yaml` en el .env local. Mantén desactivado el perfil radio al levantar el núcleo.

## Tras cada reinicio de labs

Comprueba el enlace dedicado enp109s0, 192.168.10.1/24 hacia 192.168.10.2, 1 Gb/s y MTU 1500. Cierra cargas intensivas. Conecta el módulo y ejecuta los dos comandos.

```bash
sudo scripts/campo/host-fix21.sh --aplicar
sudo scripts/campo/host-fix21.sh
```

La IRQ de la NIC pasó de 163 a 162. El script la busca por interfaz y comprueba la CPU efectiva 8. Compose limita el eNB a las CPU 12–15 mediante cpuset. El script pone a cero el runtime de fair_server en ellas (Linux 7.0 de labs). El contenedor recibe SYS_NICE, IPC_LOCK y memlock ilimitado. Los ajustes del host incluyen SCTP, gobernador performance, reposo profundo desactivado, búferes RX/TX de 32 MiB, parada de ModemManager y acceso al puerto serie. Son temporales y específicos de este equipo. Reiniciar revierte los ajustes del kernel.

## Sesión física

El permiso de la jornada terminaba el 16 de diciembre de 2026. Se requiere autorización vigente para el rango real y la instalación. El plan nominal usa B8, EARFCN 3500, 930/885 MHz, 25 PRB, 0 dB TX y 120 s. La plantilla ajusta el centro a 929,9925/884,9925 MHz. El ancla standalone queda en 931,8/886,8 MHz, EARFCN 3518, PCI 0. El módem usa APN internet, CNBS 3 y bloqueo en 3518/0. Los parámetros de OAI están en [compose.fix21.yaml](../compose.fix21.yaml), incluidos TX_SHIFT 2, CFO 0, USS G8, CP-CIoT y el segundo decodificador turbo.

Con permiso vigente documentado en el plan, exporta `OAI_IMAGE=${FIX21_IMAGE:-narrowcast-nb/oai-nbiot:campo-8bb4c94}` y ejecuta `scripts/campo/barrido.sh`. Solo tras un resultado LIBRE confirma `portadora_libre: si` en el plan. **`scripts/campo/fix21.sh --emitir` activa el módem y el eNB.** Repite el barrido y usa los controles de sesión. Revisa el apagado del módem (CFUN 0) y del eNB al terminar.

El sondeo se limita al tiempo disponible y evita consultar el IMSI. Las trazas y las IQ van a un directorio privado nuevo en /dev/shm por sesión para evitar escrituras al disco durante la recepción. Reserva al menos 1 GiB por sesión y retira las capturas al terminar. Los logs de data/campo pueden contener identificadores. Mantén privados esos datos, el plan, .env y MongoDB.
