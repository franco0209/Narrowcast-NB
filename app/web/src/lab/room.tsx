// Fondo isométrico de la vista del UE: rincón de una habitación con ventana, suelo de madera y la mesa de la electrónica.
import { P } from "./iso";

const O = [300, 150];   // esquina del fondo, a ras de suelo
/** Punto del cuarto (x, y, altura) en coordenadas del dibujo. */
const at = (x: number, y: number, z = 0) => { const [a, b] = P(x, y, z); return `${(O[0] + a).toFixed(1)},${(O[1] + b).toFixed(1)}`; };
const quad = (...p: string[]) => p.join(" ");
const TABLE = { x0: 15, x1: 275, y0: 15, y1: 255, z: 90, t: 9 };

export function Room() {
  const { x0, x1, y0, y1, z, t } = TABLE;
  const leg = (x: number, y: number) => (
    <g key={`${x}-${y}`}>
      <polygon points={quad(at(x, y + 11), at(x + 11, y + 11), at(x + 11, y + 11, z - t), at(x, y + 11, z - t))} fill="#8a5a2f" />
      <polygon points={quad(at(x + 11, y), at(x + 11, y + 11), at(x + 11, y + 11, z - t), at(x + 11, y, z - t))} fill="#6b421f" />
    </g>
  );
  return (
    <g>
      {/* paredes y suelo (tintes translúcidos: sirven en tema claro y oscuro) */}
      <polygon points="0,0 300,0 300,150 0,323" fill="#6366f1" opacity=".07" />
      <polygon points="300,0 620,0 620,335 300,150" fill="#6366f1" opacity=".13" />
      <polygon points="0,323 300,150 620,335 620,520 0,520" fill="#b7793f" opacity=".2" />
      <g stroke="#8a5a2f" strokeOpacity=".2" fill="none">
        {Array.from({ length: 16 }, (_, i) => (i + 1) * 42).map((y) => <polyline key={y} points={quad(at(0, y), at(760, y))} />)}
      </g>
      <polyline points="0,323 300,150 620,335" fill="none" stroke="#6366f1" strokeOpacity=".35" strokeWidth="5" />
      <path d="M300 0 V150" stroke="#6366f1" strokeOpacity=".25" />
      {/* ventana en la pared izquierda y su luz en el suelo */}
      <polygon points={quad(at(0, 150, 175), at(0, 270, 175), at(0, 270, 95), at(0, 150, 95))} fill="#7dd3fc" opacity=".45" stroke="#e2e8f0" strokeWidth="5" strokeLinejoin="round" />
      <path d={`M${at(0, 210, 175)} L${at(0, 210, 95)} M${at(0, 150, 135)} L${at(0, 270, 135)}`} stroke="#e2e8f0" strokeWidth="3" />
      <polygon points={quad(at(40, 285), at(130, 285), at(130, 390), at(40, 390))} fill="#fde68a" opacity=".16" />
      {/* mesa */}
      <polygon points={quad(at(x0 + 20, y0 + 30), at(x1 + 25, y0 + 30), at(x1 + 25, y1 + 25), at(x0 + 20, y1 + 25))} fill="#1e1b4b" opacity=".09" />
      {leg(x0 + 6, y0 + 6)}{leg(x1 - 17, y0 + 6)}{leg(x0 + 6, y1 - 17)}{leg(x1 - 17, y1 - 17)}
      <polygon points={quad(at(x0, y1, z), at(x1, y1, z), at(x1, y1, z - t), at(x0, y1, z - t))} fill="#a8713d" />
      <polygon points={quad(at(x1, y0, z), at(x1, y1, z), at(x1, y1, z - t), at(x1, y0, z - t))} fill="#80522a" />
      <polygon points={quad(at(x0, y0, z), at(x1, y0, z), at(x1, y1, z), at(x0, y1, z))} fill="#d7a56d" stroke="#f0c796" />
      <g stroke="#a8713d" strokeOpacity=".4" fill="none">
        {[1, 2, 3, 4, 5].map((i) => <polyline key={i} points={quad(at(x0, y0 + i * 40, z), at(x1, y0 + i * 40, z))} />)}
      </g>
    </g>
  );
}
