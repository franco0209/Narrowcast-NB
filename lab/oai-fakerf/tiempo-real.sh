#!/usr/bin/env bash
# Mide si esta PC entrega a tiempo las muestras de OAI, con la configuracion de campo (data/rf-plan.yaml) y SIN USRP:
# no emite nada. Requiere el nucleo arriba (docker compose up -d) y el eNB real apagado.
#   uso: lab/oai-fakerf/tiempo-real.sh [segundos]     (por defecto 300)
set -euo pipefail
cd "$(dirname "$0")/../.."
SEG=${1:-300}
PLAN=${PLAN:-$PWD/data/rf-plan.yaml}
C=nb-tiempo-real
trap 'docker rm -f $C >/dev/null 2>&1 || true' EXIT
docker rm -f $C >/dev/null 2>&1 || true
docker run -d --name $C --network narrowcast-nb-core --ip 10.44.0.45 --cap-add SYS_NICE -e ENB_IP=10.44.0.45 -e RF_PLAN=/plan.yaml \
  -v "$PWD/config/oai/enb.nbiot.conf.tmpl":/config/enb.nbiot.conf.tmpl:ro -v "$PWD/scripts/oai-enb-start.sh":/start.sh:ro \
  -v "$PLAN":/plan.yaml:ro --entrypoint sleep "${OAI_IMAGE:-narrowcast-nb/oai-nbiot:local}" $((SEG + 120)) >/dev/null
docker cp lab/oai-fakerf/fakedev_tiempo.c $C:/tmp/fakedev.c
docker exec $C sh -c 'mkdir -p /opt/fake && gcc -shared -fPIC -O2 -o /opt/fake/liboai_fakedev.so /tmp/fakedev.c -I/opt/oai/targets/ARCH/COMMON -I/opt/oai/common/utils -I/opt/oai/openair1 -I/opt/oai &&
  ln -sf /opt/fake/liboai_fakedev.so /opt/oai/cmake_targets/lte_build_oai/build/liboai_device.so'
# Seguro: sin la radio falsa en su sitio, OAI cargaria UHD y EMITIRIA por un USRP conectado
docker exec $C sh -c '[ "$(readlink -f /opt/oai/cmake_targets/lte_build_oai/build/liboai_device.so)" = /opt/fake/liboai_fakedev.so ]' ||
  { echo "ERROR: la radio falsa no esta instalada; no arranco OAI"; exit 1; }
echo "Midiendo ${SEG} s (una linea cada 10 s)..."
docker exec $C sh -c "cd /opt/oai/cmake_targets/lte_build_oai/build; timeout $SEG stdbuf -o0 -e0 bash /start.sh > /tmp/oai.log 2>&1; echo \$? > /tmp/rc" || true
docker exec $C sh -c 'grep -a "\[TIEMPO\]" /tmp/oai.log; echo "codigo de salida: $(cat /tmp/rc) (124 = llego al final; otro = OAI se cerro solo)"'
docker exec $C grep -aq "\[TIEMPO\]" /tmp/oai.log || { echo "SIN MEDIDAS: la radio no arranco (¿MME caido o red mcc/mnc rechazada?)"; docker exec $C grep -a -m3 "S1AP\]\[E\]" /tmp/oai.log || true; exit 1; }
