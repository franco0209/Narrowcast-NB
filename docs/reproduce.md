# Reproducir

Fuente de datos: `compose.yaml`, `docker/`, `conformance/`. Detalle paso a paso: [instalación en un equipo nuevo](docencia/operacion/instalacion-laptop-nueva.md) y [puesta en marcha](docencia/operacion/puesta-en-marcha.md).

## Requisitos
Linux x86_64 con AVX2, 20 GB libres, Git, Docker Engine con Compose v2 y el módulo SCTP. Se probó en Ubuntu y en WSL2 (Ubuntu 22.04 con Docker Engine nativo y 12 GB de RAM asignados).

## 1. Instalar
```bash
git clone https://github.com/franco0209/Narrowcast-NB.git && cd Narrowcast-NB
git checkout fix/oai-sib1-banda        # mientras los parches de OAI no estén en main
cp .env.example .env                   # cambia MQTT_PASS; .env no se versiona
mkdir -p data && sudo modprobe sctp
docker compose build mme webui app     # compila el fork de Open5GS
docker compose up -d
docker build -t narrowcast-nb/oai-nbiot:local docker/oai-nbiot     # 20 min o más
```
**Se espera:** `docker compose ps` con todo en marcha (`subscriber-provisioner` termina solo); panel en <http://127.0.0.1:8080>, WebUI en <http://127.0.0.1:9999>. Comprobación del parche de OAI (un número mayor que 0):
```bash
docker run --rm --entrypoint grep narrowcast-nb/oai-nbiot:local -c BAND_NB_IoT /opt/oai/openair2/RRC/LITE/MESSAGES/asn1_msg_NB_IoT.c
```

## 2. Laboratorio (OAI con radio falsa, no emite)
```bash
docker compose --profile oailab create oai-lab && docker start nb-oai-lab
until grep -q "eNB arrancando" data/oai-lab/oai.log 2>/dev/null; do sleep 5; done
docker stop nb-oai-lab
```
En el panel: **Laboratorio → Preparar → Registrar nodo** (~45 s). **Se espera:** nodo registrado con IP `10.58.x.x` y `Attach complete` en `docker logs nb-mme`. A 50 PRB el log de OAI avisa `PRB 22 no es un ancla valida`: es normal en el laboratorio.

Para las funciones NB-IoT del MME en el laboratorio, añade a `.env`:
`COMPOSE_FILE=compose.yaml:conformance/compose/fork-opciones.yaml`

## 3. Banco de conformidad
Instrucciones, abonados de prueba y destinos `upstream`/`fork`: [conformance/README.md](../conformance/README.md). **Se espera:** contra el original, las brechas fallan como `xfail` estricto; contra el fork, pasan.

## 4. Radio real
Solo con autorización escrita: [rf-safety.md](rf-safety.md) y [prueba de campo](operacion/prueba-de-campo.md).

## Problemas
[Tabla de síntomas](docencia/README-completo.md#troubleshooting).
