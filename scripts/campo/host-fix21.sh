#!/usr/bin/env bash
# Perfil temporal del X300 en labs. Sin argumentos solo consulta.
set -euo pipefail
cd "$(dirname "$0")/../.."
nic=enp109s0
mapfile -t irqs < <(awk -v n="$nic" '$NF==n && $1~/^[0-9]+:$/ {sub(/:$/, "", $1); print $1}' /proc/interrupts)
[[ ${#irqs[@]} == 1 ]] || { echo "Se esperaba una IRQ de $nic"; exit 1; }
irq=${irqs[0]}
dir=/proc/irq/$irq
rt=/sys/kernel/debug/sched/fair_server
case ${1:-} in
  --aplicar)
    [[ $EUID == 0 ]] || { echo "Se requiere sudo"; exit 1; }
    ip route get 192.168.10.2 | grep -q "dev $nic "
    for cpu in 12 13 14 15; do
      [[ -w $rt/cpu$cpu/runtime ]] || { echo "Falta fair_server CPU $cpu"; exit 1; }
    done
    if [[ -n ${PKEXEC_UID:-} ]]; then export SUDO_USER=$(id -un "$PKEXEC_UID"); fi
    scripts/campo/ajustes-host.sh
    for cpu in 12 13 14 15; do echo 0 > "$rt/cpu$cpu/runtime"; done
    echo 8 > "$dir/smp_affinity_list"
    ;;
  "") ;;
  *) exit 64 ;;
esac
echo "$nic IRQ $irq, CPU efectiva $(cat "$dir/effective_affinity_list")"
[[ $(cat "$dir/effective_affinity_list") == 8 ]] || exit 1
for cpu in 12 13 14 15; do
  f=$rt/cpu$cpu/runtime
  if [[ ! -r $f ]]; then echo "Ejecutar con sudo para consultar fair_server"; exit 2; fi
  echo "CPU $cpu fair_server runtime $(cat "$f")"
  [[ $(cat "$f") == 0 ]] || exit 1
done
