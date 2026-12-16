#!/usr/bin/env bash
# Banco aislado, PLMN 001/01. Argumentos: IP MME, JSON de prueba, contenedor PGW-U.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
py=${CONF_PY:-$root/conformance/.venv/bin/python}
token="NB1-$(python3 -c 'import secrets; print(secrets.token_hex(8))')"
name="udp-test-${token:4:8}"
work=$(mktemp -d)
cleanup() {
  docker rm -f "$name" >/dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT
printf '%s\n' "$token" | docker run --rm -i --name "$name" --network "container:$3" \
  --cap-drop ALL --read-only -v "$root/scripts/campo/udp-probe.py:/probe.py:ro" \
  --entrypoint python narrowcast-nb/app:campo-fix21 /probe.py > "$work/udp" &
for _ in {1..60}; do
  grep -q '^READY' "$work/udp" && break
  sleep .1
done
grep -q '^READY' "$work/udp" || { echo "El receptor no arrancó"; exit 1; }
"$py" "$root/conformance/probe_cp.py" "$1" "$2" "$token" | tee "$work/ue"
ip=$(awk '/^Attach complete/{print $NF}' "$work/ue")
for _ in {1..50}; do
  if [[ -n $ip ]] && grep -Fxq "RECEIVED $ip" "$work/udp"; then
    echo "PASS: PGW-U confirmó 20 bytes de $ip con el identificador de esta prueba"
    exit 0
  fi
  sleep .1
done
echo "Sin confirmación UDP"
exit 1
