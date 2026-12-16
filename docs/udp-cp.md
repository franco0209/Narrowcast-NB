# Prueba UDP de subida con el SIM7000G

El perfil CP2 usa el [MME experimental](https://github.com/franco0209/open5gs-nbiot/commit/0efff7c8e84d2687b9a39de1c9a9e4d082e60434) y conserva los ajustes de radio [fix21](fix21.md). El objetivo es verificar un mensaje de 20 bytes de una sesión conectada. El banco sin radio demostró la entrega hasta el socket del PGW-U con UE y eNB emulados. El SIM7000G físico también entregó un datagrama al PGW-U en la [sesión 121242](bitacoras/2026-12-16.md). El MME rechazó el acceso posterior con cabecera NAS `0x5`. Falta verificar envíos repetidos.

## Panel

1. Abre **Radio de campo**. Si el MME ya indica campo-cp2, consérvalo. Si indica campo-cp1, selecciona **Habilitar prueba UDP · CP2** con el laboratorio inactivo. El cambio reinicia el MME. **Volver a CP1** recupera el perfil anterior.
2. Prepara el equipo y el módem. Haz un barrido nuevo. Comprueba el permiso vigente y la conexión real. En Control de sesión, marca **Tras el registro, enviar 20 bytes de prueba al PGW-U por UDP**. El envío está desactivado por defecto.
3. Solo en una sesión autorizada, confirma e inicia la prueba. El módem intenta el envío una vez después de CEREG si quedan al menos 35 segundos de sondeo. El receptor escucha en el espacio de red del PGW-U y termina al recibir el reto o al cerrar la sesión.
4. Despliega la sesión en el historial. **UDP recibido · 20 bytes** requiere registro del módem y del MME, reenvío NAS en el MME, contenido exacto y dirección de origen coincidente con CGPADDR. El mensaje local de CASEND solo confirma aceptación por el módem.

Los registros privados de cada sesión permiten separar las etapas. En modem.log busca las líneas UDP de activación PDP, apertura y envío. En mme.log busca NB probe. En udp.log, READY indica que el receptor arrancó y RECEIVED confirma el reto. Si solo aparece READY, revisa también udp-error.log y la captura S1AP. Las variantes de firmware pueden diferir en los comandos o respuestas. La secuencia de comandos sigue el [manual SIM7000, capítulos 5 y 18](https://files.waveshare.com/upload/3/3c/SIM7000_Series_AT_Command_Manual_V1.05.pdf).

## Alcance

El MME valida que el UE NB-IoT esté registrado, que el bearer esté activo y que el mensaje ESM DATA TRANSPORT llegue protegido por integridad NAS con contador creciente. Acepta únicamente el formato de prueba NB1 con 16 dígitos hexadecimales aleatorios, IPv4 del bearer y destino 10.58.0.1 UDP 7777. El adaptador utiliza el extremo GTP-U existente del SGW-U. No hay negociación S11-U, reanudación desde idle con Control Plane Service Request, tráfico de bajada, MQTT ni acceso general a Internet. EEA0 deja el contenido sin cifrar. Solo se usan identificadores de prueba sin datos sensibles.

## Reconstrucción y banco sin radio

Con Docker, los requisitos de [conformidad](../conformance/README.md), PyYAML y las imágenes del perfil fix21, desde la raíz:

```bash
docker compose -f compose.yaml -f compose.usrp-red.yaml -f compose.fix21.yaml -f compose.cp2.yaml build mme app
CONF_PY="$PWD/conformance/.venv/bin/python" python3 conformance/bench_cp.py
```

El banco necesita libre 10.46.0.0/24. Crea un núcleo temporal, un abonado sintético y un receptor independiente. Verifica el datagrama después de Milenage y EIA2 y elimina sus contenedores y volumen al finalizar. El resultado de banco nunca se registra como sesión física. Para actualizar una instalación existente, detén las sesiones antes de reiniciar el servicio de usuario narrowcast-campo y recrear únicamente la app con el perfil de campo.
