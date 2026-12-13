#!/usr/bin/env bash
# Barrido de espectro SOLO RECEPCIÓN (no emite) del par bajada/subida de data/rf-plan.yaml con el USRP.
# Sale con 0 si ambos tramos están libres (ningún bloque de 1 MHz > 6 dB sobre el piso) y con 3 si no.
# Uso: scripts/campo/barrido.sh            Requisitos: USRP accesible, imagen de OAI, python3 con numpy.
# Si sale libre, márcalo en el plan (portadora_libre: sí) antes de emitir; si no, elige otra frecuencia.
set -uo pipefail
case "${1:-}" in -h|--help) sed -n '2,/^set /{/^set /d;s/^# \{0,1\}//;p}' "$0"; exit 0;; esac
cd "$(dirname "$0")/../.."
PLAN=${RF_PLAN:-data/rf-plan.yaml}; IMG=${OAI_IMAGE:-narrowcast-nb/oai-nbiot:local}; ARGS=${USRP_ARGS:-type=x300}
get() { sed -n "s/^$1:[[:space:]]*\"\{0,1\}\([^\"#]*\)\"\{0,1\}[[:space:]]*\(#.*\)\{0,1\}\$/\1/p" "$PLAN" 2>/dev/null | sed 's/[[:space:]]*$//' | head -n1; }
DL=$(get dl_freq_hz); UL=$(get ul_freq_hz); NRB=$(get n_rb_dl); NRB=${NRB:-50}
[ -n "$DL" ] && [ -n "$UL" ] || { echo "ERROR: faltan dl_freq_hz / ul_freq_hz en $PLAN"; exit 1; }
RATE=$([ "$NRB" = 25 ] && echo 7.68e6 || echo 15.36e6)
OUT=data/campo/barrido; mkdir -p $OUT
for f in "$DL" "$UL"; do
  [[ "$f" =~ ^[0-9]+$ ]] || { echo "ERROR: frecuencia no válida"; exit 1; }
  rm -f "$OUT/rx_$f.dat" || exit 1
  timeout 35 docker run --rm --network host -v "$PWD/$OUT":/cap \
    --entrypoint /usr/lib/uhd/examples/rx_samples_to_file "$IMG" --args "$ARGS" --freq "$f" \
    --rate "$RATE" --gain 20 --nsamps 3000000 --type short --file "/cap/rx_$f.dat" > "$OUT/uhd_$f.log" 2>&1 \
    || { echo "ERROR: no se pudo capturar en $f Hz"; tail -8 "$OUT/uhd_$f.log"; exit 1; }
  [ "$(stat -c%s "$OUT/rx_$f.dat" 2>/dev/null)" = 12000000 ] || { echo "ERROR: captura incompleta en $f Hz"; exit 1; }
done
python3 - "$OUT" "$DL" "$UL" "$RATE" "$NRB" <<'PY' | tee -a "$OUT/barridos.txt"
import sys, datetime, numpy as np
out, dl, ul, fs, nrb = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
N=4096; half=(5e6 if nrb==50 else 2.5e6)
def bloques(f0):
    x=np.fromfile(f"{out}/rx_{int(f0)}.dat",dtype=np.int16).astype(np.float32).reshape(-1,2); x=(x[:,0]+1j*x[:,1])/32768
    if not np.any(x): sys.exit("ERROR: captura sin muestras útiles")
    x=x[len(x)//10:]; segs=x[:len(x)//N*N].reshape(-1,N)*np.hanning(N)
    psd=10*np.log10(np.mean(np.abs(np.fft.fftshift(np.fft.fft(segs,axis=1),axes=1))**2,axis=0)+1e-20)
    fr=(np.arange(N)-N/2)*fs/N; psd[np.abs(fr)<20e3]=np.median(psd); floor=np.median(psd[np.abs(fr)<=half])
    return [round(float(10*np.log10(np.mean(10**(psd[(fr>=c)&(fr<c+1e6)]/10)))-floor),1) for c in np.arange(-half,half,1e6)]
d,u=bloques(dl),bloques(ul); ok=max(d)<6 and max(u)<6
print(datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), f"DL {dl/1e6:.1f} MHz max {max(d)} dB | UL {ul/1e6:.1f} MHz max {max(u)} dB ->", "LIBRE" if ok else "OCUPADO")
print("  DL", d); print("  UL", u)
sys.exit(0 if ok else 3)
PY
code=${PIPESTATUS[0]}; rm -f "$OUT"/rx_*.dat; exit $code
