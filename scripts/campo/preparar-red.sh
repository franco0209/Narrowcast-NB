#!/usr/bin/env bash
# Prepara el núcleo para la prueba de campo: MME con la red PLMN de la SIM (mcc/mnc de data/rf-plan.yaml).
# Uso: scripts/campo/preparar-red.sh [--nbiot]
#   --nbiot  activa además las funciones NB-IoT del fork (eNB de OAI marcado como NB-IoT, PSM, eDRX, S1-U data).
# Genera data/campo/mme.yaml y data/campo/compose.campo.yaml (fuera de Git). Aplicar con:
#   docker compose -f compose.yaml -f data/campo/compose.campo.yaml up -d --no-deps --force-recreate mme
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "$0"; exit 0;; esac
cd "$(dirname "$0")/../.."
PLAN=${RF_PLAN:-data/rf-plan.yaml}
get() { sed -n "s/^$1:[[:space:]]*\"\{0,1\}\([^\"#]*\)\"\{0,1\}[[:space:]]*\(#.*\)\{0,1\}\$/\1/p" "$PLAN" 2>/dev/null | sed 's/[[:space:]]*$//' | head -n1; }
MCC=$(get mcc); MNC=$(get mnc); MCC=${MCC:-001}; MNC=${MNC:-01}
[[ "$MCC" =~ ^[0-9]{3}$ && "$MNC" =~ ^[0-9]{2,3}$ ]] || { echo "ERROR: mcc/mnc no válidos en $PLAN ($MCC/$MNC)"; exit 1; }
mkdir -p data/campo
sed "s/plmn_id: { mcc: 001, mnc: 01 }/plmn_id: { mcc: $MCC, mnc: $MNC }/g" config/open5gs/mme.yaml > data/campo/mme.yaml
if [ "${1:-}" = "--nbiot" ]; then
  # eNB_ID del eNB de OAI (config/oai/enb.nbiot.conf.tmpl: 0xe00). Opciones descritas en NBIOT.md del fork.
  python3 - data/campo/mme.yaml <<'PY'
import sys
p=sys.argv[1]; s=open(p).read()
bloque="  nbiot:\n    s1u_data: true\n    enb_id:\n      - 0xe00\n  psm:\n    enabled: true\n  edrx:\n    enabled: true\n"
assert "\n  network_name:" in s, "no encuentro network_name en mme.yaml"
open(p,"w").write(s.replace("\n  network_name:", "\n"+bloque+"  network_name:",1))
PY
fi
cat > data/campo/compose.campo.yaml <<YAML
# Generado por scripts/campo/preparar-red.sh: MME con PLMN $MCC/$MNC${1:+ y funciones NB-IoT}.
services:
  mme:
    volumes:
      - ./data/campo/mme.yaml:/etc/open5gs/mme.yaml:ro
YAML
echo "MME de campo: PLMN $MCC/$MNC ${1:+(+ NB-IoT del fork)} -> data/campo/mme.yaml"
grep -c "mcc: $MCC" data/campo/mme.yaml >/dev/null
