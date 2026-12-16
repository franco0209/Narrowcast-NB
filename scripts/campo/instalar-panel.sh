#!/usr/bin/env bash
# Ejecutar como usuario de escritorio con acceso a Docker.
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p "$HOME/.config/systemd/user"
install -d -m 700 .campo
cat > "$HOME/.config/systemd/user/narrowcast-campo.service" <<UNIT
[Unit]
Description=Narrowcast NB · control local del X300
[Service]
WorkingDirectory=$PWD
ExecStart=/usr/bin/python3 scripts/campo/panel.py
Restart=on-failure
UMask=0077
[Install]
WantedBy=default.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now narrowcast-campo.service
