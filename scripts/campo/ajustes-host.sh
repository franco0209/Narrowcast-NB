#!/usr/bin/env bash
# Ajustes del equipo para que OAI intente sostener el tiempo real con un USRP (se pierden al reiniciar).
# Uso: sudo scripts/campo/ajustes-host.sh        Deshacer: reiniciar el equipo.
set -euo pipefail
case "${1:-}" in -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "$0"; exit 0;; esac
[ "$(id -u)" = 0 ] || { echo "Ejecuta con sudo: sudo $0"; exit 1; }
modprobe sctp
for g in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do echo performance > "$g"; done
sysctl -q -w net.core.wmem_max=33554432 net.core.rmem_max=33554432
for f in /sys/devices/system/cpu/cpu*/cpuidle/state[1-9]/disable; do [ -e "$f" ] && echo 1 > "$f"; done
systemctl stop ModemManager 2>/dev/null || true          # ocupa /dev/ttyACM* (puerto del módulo)
for p in /dev/ttyACM* /dev/ttyUSB*; do [ -e "$p" ] && [ -n "${SUDO_USER:-}" ] && setfacl -m "u:$SUDO_USER:rw" "$p"; done
echo "Gobernador: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor) | wmem_max: $(sysctl -n net.core.wmem_max) | ModemManager: $(systemctl is-active ModemManager 2>/dev/null || true)"
g=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor); w=$(sysctl -n net.core.wmem_max)
[ "$g" = performance ] && [ "$w" -ge 33554432 ] && echo "OK: equipo listo para la prueba (vale hasta el próximo reinicio)" \
  || echo "AVISO: algún ajuste no se aplicó (gobernador=$g, wmem_max=$w); la CPU puede no sostener el tiempo real"
