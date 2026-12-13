#!/usr/bin/env bash
# Construye y prueba una imagen separada. No toca :local ni inicia el eNB.
set -euo pipefail
cd "$(dirname "$0")/../.."
rev=4aeb77c1146abda44e56ac7118c6a5f619d9d399
image=narrowcast-nb/oai-nbiot:campo-${rev:0:7}
if [[ ${1:-} == --nombre ]]; then echo "$image"; exit; fi
verificar() {
  local actual
  actual=$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$image")
  [[ "$actual" == "$rev" ]] || { echo "Revisión de imagen incorrecta"; exit 1; }
  docker run --network none --rm --entrypoint bash "$image" -ec '
  cd /opt/oai/cmake_targets/lte_build_oai/build
  test "$(readlink -f liboai_device.so)" = "$PWD/liboai_usrpdevif.so"
  test -x /usr/lib/uhd/examples/rx_samples_to_file
  command -v uhd_usrp_probe >/dev/null
  dependencias=$(ldd lte-softmodem liboai_usrpdevif.so)
  if grep "not found" <<<"$dependencias"; then exit 1; fi
  ./narrowcast_sib1
  python3 /opt/oai/tests/narrowcast/run.py'
  echo "Imagen verificada: $image"
}
case "${1:-}" in
  --verificar) verificar; exit 0 ;;
  --help|-h) echo "imagen.sh [--nombre|--verificar]. Sin argumentos construye y verifica."; exit 0 ;;
  "") ;;
  *) exit 64 ;;
esac
docker image inspect narrowcast-nb/oai-nbiot:local >/dev/null || {
  echo "Falta la imagen base del laboratorio :local. Véase docs/campo.md." >&2; exit 1; }
tmp=$(mktemp -d)
trap 'rm -f "$tmp/oai.tar"; rm -rf "$tmp/fork"; rmdir "$tmp"' EXIT
repo=${OAI_SRC:-../oai-nbiot}
if ! git -C "$repo" cat-file -e "$rev^{commit}" 2>/dev/null; then
  repo=$tmp/fork
  git init -q "$repo"
  git -C "$repo" fetch --depth=1 https://github.com/franco0209/oai-nbiot.git "$rev"
fi
git -C "$repo" archive -o "$tmp/oai.tar" "$rev"
DOCKER_BUILDKIT=1 docker build --network none --build-arg REV="$rev" --build-arg JOBS="${JOBS:-4}" \
  -f docker/oai-nbiot/Dockerfile.campo -t "$image" "$tmp"
verificar
