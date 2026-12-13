# eNB NB-IoT de OpenAirInterface (rama develop-nb-iot, 2020). Solo soporta Ubuntu 14.04/16.04.
FROM ubuntu:16.04

ARG DEBIAN_FRONTEND=noninteractive
ARG OAI_REPO=https://gitlab.eurecom.fr/oai/openairinterface5g.git
ARG OAI_BRANCH=develop-nb-iot
ARG OAI_COMMIT=677bbab27b0d1d3ca0ad54e7c32748dc64a0a690
# Hardware del eNB: USRP (UHD). Cambiar a "none" para compilar sin radio (solo S1/stack).
ARG OAI_HW=USRP

RUN apt-get update \
    && apt-get install -y --no-install-recommends sudo git ca-certificates lsb-release iproute2 iputils-ping \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt
# Clon superficial (~50 MB); el historial completo pesa varios GB. El commit fijado debe ser la punta de la rama.
RUN git clone --depth 1 --branch "${OAI_BRANCH}" "${OAI_REPO}" oai \
    && cd oai \
    && test "$(git rev-parse HEAD)" = "${OAI_COMMIT}"

WORKDIR /opt/oai
# El script de OAI clona protobuf-c sin fijar versión; la actual exige C++17 (no existe en Ubuntu 16.04).
# Se fija v1.3.3, compatible con el protobuf 2.6.1 que instala el mismo script.
RUN sed -i 's#git clone https://github.com/protobuf-c/protobuf-c.git#git clone --branch v1.3.3 --depth 1 https://github.com/protobuf-c/protobuf-c.git#' cmake_targets/tools/build_helper \
    && grep -q 'branch v1.3.3' cmake_targets/tools/build_helper
RUN . ./oaienv && cd cmake_targets \
    && ./build_oai -I --eNB -x -w "${OAI_HW}" --install-system-files 2>&1 | tail -n 200 \
    && ls -l lte_build_oai/build/lte-softmodem \
    && rm -rf /var/lib/apt/lists/* /opt/oai/.git

# CORRECCION de OAI (unica modificacion de codigo): el decodificador S1AP descarta el Initial Context Setup Request si trae
# el IE Masked-IMEISV (id 192) que Open5GS envia; se omite ese IE en vez de devolver error. Ver docker/oai-nbiot/README.md.
COPY patch-s1ap.py /tmp/patch-s1ap.py
RUN python3 /tmp/patch-s1ap.py \
    && cd cmake_targets/lte_build_oai/build && (make -j2 lte-softmodem > /tmp/make.log 2>&1 || { tail -n 30 /tmp/make.log; exit 1; }) \
    && tail -n 2 /tmp/make.log && ls -l lte-softmodem && rm -f /tmp/patch-s1ap.py /tmp/make.log

# CORRECCION de OAI: el MIB-NB anunciaba eutra-CRS-SequenceInfo = 8 (fijo, con un TODO), que no corresponde al PRB 22
# donde la capa fisica pone el ancla NB-IoT. Se calcula segun TS 36.213 Tabla 16.0-1 (25 PRB -> 26). Capa aparte para
# no recompilar OAI entero. Ver docker/oai-nbiot/README.md.
COPY patch-nbiot-mib.py /tmp/patch-nbiot-mib.py
RUN python3 /tmp/patch-nbiot-mib.py \
    && cd cmake_targets/lte_build_oai/build && (make -j2 lte-softmodem > /tmp/make.log 2>&1 || { tail -n 30 /tmp/make.log; exit 1; }) \
    && tail -n 2 /tmp/make.log && ls -l lte-softmodem && rm -f /tmp/patch-nbiot-mib.py /tmp/make.log

# CORRECCION de OAI: el SIB1-NB transmitido anunciaba freqBandIndicator = 28 (fijo). Se usa la banda del .conf.
COPY patch-nbiot-sib1.py /tmp/patch-nbiot-sib1.py
RUN python3 /tmp/patch-nbiot-sib1.py \
    && cd cmake_targets/lte_build_oai/build && (make -j2 lte-softmodem > /tmp/make.log 2>&1 || { tail -n 30 /tmp/make.log; exit 1; }) \
    && tail -n 2 /tmp/make.log && ls -l lte-softmodem && rm -f /tmp/patch-nbiot-sib1.py /tmp/make.log

# NPDSCH/NPDCCH: OAI escribia datos sobre las senales de referencia en los simbolos 5, 7 y 12 (patch-nbiot-nrs.py)
COPY patch-nbiot-nrs.py /tmp/patch-nbiot-nrs.py
RUN python3 /tmp/patch-nbiot-nrs.py \
    && cd cmake_targets/lte_build_oai/build && (make -j2 lte-softmodem > /tmp/make.log 2>&1 || { tail -n 30 /tmp/make.log; exit 1; }) \
    && tail -n 2 /tmp/make.log && ls -l lte-softmodem && rm -f /tmp/patch-nbiot-nrs.py /tmp/make.log

COPY entrypoint.sh /usr/local/bin/nb-oai-entrypoint
RUN chmod +x /usr/local/bin/nb-oai-entrypoint
ENTRYPOINT ["nb-oai-entrypoint"]
