// Ilustraciones isométricas del nodo (vista del UE). Cada pieza se dibuja alrededor de su propio origen.
// Ejes: x baja hacia la derecha, y baja hacia la izquierda, z sube. El mapa general sigue usando `art.tsx`.
import { ReactNode, useEffect, useRef, useState } from "react";
import { animate, motion } from "framer-motion";
import { EASE } from "./art";

const C = Math.cos(Math.PI / 6), S = 0.5, K = S / C;   // K: achatamiento de una circunferencia vista en isométrico
type Pt = [number, number];
export const P = (x: number, y: number, z = 0): Pt => [(x - y) * C, (x + y) * S - z];
const pts = (a: Pt[]) => a.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");

const Grad = ({ id, stops, h = false }: { id: string; stops: [number, string][]; h?: boolean }) => (
  <linearGradient id={id} x1="0" y1="0" x2={h ? 1 : 0} y2={h ? 0 : 1}>{stops.map(([o, c]) => <stop key={o} offset={o} stopColor={c} />)}</linearGradient>
);
export const IsoDefs = () => (
  <defs>
    <Grad id="i-pcb" stops={[[0, "#2b2f36"], [0.5, "#191c22"], [1, "#0e1014"]]} />
    <Grad id="i-blue" stops={[[0, "#3b76f0"], [1, "#1e3a8a"]]} />
    <Grad id="i-metal" stops={[[0, "#f8fafc"], [0.35, "#c3c9d2"], [0.6, "#e4e8ee"], [1, "#9aa2ae"]]} />
    <Grad id="i-gold" stops={[[0, "#fde68a"], [0.5, "#d4a017"], [1, "#8a6408"]]} />
    <Grad id="i-pot" h stops={[[0, "#8f3412"], [0.28, "#e8743b"], [0.45, "#f59a5f"], [0.7, "#c9561f"], [1, "#7a2a0e"]]} />
    <Grad id="i-rim" h stops={[[0, "#b0471a"], [0.35, "#ffab70"], [0.7, "#e0662a"], [1, "#963813"]]} />
    <Grad id="i-leafA" stops={[[0, "#86e07a"], [0.5, "#36b45a"], [1, "#14713d"]]} />
    <Grad id="i-leafB" stops={[[0, "#3fae57"], [0.6, "#1c8047"], [1, "#0d5132"]]} />
    <Grad id="i-glass" h stops={[[0, "#ffffffaa"], [0.2, "#ffffff22"], [0.75, "#ffffff08"], [1, "#ffffff66"]]} />
    <Grad id="i-water" h stops={[[0, "#0369a1"], [0.35, "#38bdf8"], [1, "#075985"]]} />
    <Grad id="i-case" h stops={[[0, "#dbeafe"], [0.3, "#60a5fa"], [1, "#1e3a8a"]]} />
    <radialGradient id="i-soil"><stop offset="0" stopColor="#8a5a30" /><stop offset=".75" stopColor="#5a341a" /><stop offset="1" stopColor="#331c0c" /></radialGradient>
    <radialGradient id="i-shadow"><stop offset="0" stopColor="#1e1b4b" stopOpacity=".32" /><stop offset="1" stopColor="#1e1b4b" stopOpacity="0" /></radialGradient>
  </defs>
);

// ---------------------------------------------------------------- primitivas
/** Dibuja contenido plano (coordenadas x,y) apoyado en la cara superior a la altura `z`. */
const Top = ({ z, children }: { z: number; children: ReactNode }) => <g transform={`matrix(${C} ${S} ${-C} ${S} 0 ${-z})`}>{children}</g>;
/** Igual, sobre una cara vertical frontal-izquierda (u a lo largo de x, v hacia abajo). */
const Face = ({ x, y, z, children }: { x: number; y: number; z: number; children: ReactNode }) => {
  const [e, f] = P(x, y, z);
  return <g transform={`matrix(${C} ${S} 0 1 ${e} ${f})`}>{children}</g>;
};
function Box({ x, y, z = 0, w, d, h, top, left, right, edge = "#0007" }: { x: number; y: number; z?: number; w: number; d: number; h: number; top: string; left: string; right: string; edge?: string }) {
  return (
    <g stroke={edge} strokeWidth=".6" strokeLinejoin="round">
      <polygon points={pts([P(x, y + d, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x, y + d, z + h)])} fill={left} />
      <polygon points={pts([P(x + w, y, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x + w, y, z + h)])} fill={right} />
      <polygon points={pts([P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)])} fill={top} />
    </g>
  );
}
const METAL = { top: "url(#i-metal)", left: "#a8b0bb", right: "#6b7380" };
const CHIP = { top: "#23262e", left: "#14161b", right: "#0b0c10" };
const Txt = ({ x, y, s, fill, children, start = false }: { x: number; y: number; s: number; fill: string; children: ReactNode; start?: boolean }) => (
  <text x={x} y={y} fontSize={s} fill={fill} textAnchor={start ? "start" : "middle"} fontFamily="ui-monospace,monospace" fontWeight="700">{children}</text>
);
/** Cilindro vertical entre las alturas z0 y z1 (centrado en el origen). */
const barrel = (r: number, z0: number, z1: number, r1 = r) => `M${-r} ${-z0} L${-r1} ${-z1} A${r1} ${r1 * K} 0 0 0 ${r1} ${-z1} L${r} ${-z0} A${r} ${r * K} 0 0 1 ${-r} ${-z0} Z`;
const Disc = ({ z, r, ...p }: { z: number; r: number } & React.SVGProps<SVGEllipseElement>) => <ellipse cx="0" cy={-z} rx={r} ry={r * K} {...p} />;
const Shadow = ({ r, y = 0 }: { r: number; y?: number }) => <ellipse cx="0" cy={y} rx={r} ry={r * K} fill="url(#i-shadow)" />;
const Blink = ({ dur }: { dur: string }) => <animate attributeName="opacity" values="1;.2;1" dur={dur} repeatCount="indefinite" />;

// ---------------------------------------------------------------- ESP32
const PIN_TOP = "VIN GND D13 D12 D14 D27 D26 D25 D33 D32 D35 D34 VN VP EN".split(" ");
const PIN_BOT = "3V3 GND D15 D2 D4 RX2 TX2 D5 D18 D19 D21 RX0 TX0 D22 D23".split(" ");
const PX = PIN_TOP.map((_, i) => 24 + i * 15);

export function IsoEsp32({ busy = false }: { busy?: boolean }) {
  const W = 260, H = 134, T = 7;
  return (
    <g>
      <Top z={-22}><rect x="4" y="4" width={W} height={H} rx="16" fill="#1e1b4b" opacity=".14" /></Top>
      {[9, H - 9].map((y) => (
        <g key={y}><Box x={18} y={y - 4} z={-6} w={222} d={8} h={6} top="#222" left="#17191f" right="#0b0c10" />
          {PX.map((x) => <Box key={x} x={x - 1} y={y - 1} z={-17} w={2} d={2} h={11} top="#d4a017" left="#d4a017" right="#8a6408" edge="none" />)}</g>
      ))}
      <Box x={0} y={0} w={W} d={H} h={T} top="url(#i-pcb)" left="#23272e" right="#15181d" edge="#050608" />
      <Top z={T}>
        {PX.map((x, i) => [[9, 21, PIN_TOP[i]], [H - 9, H - 17, PIN_BOT[i]]].map(([y, ty, n]) => (
          <g key={`${x}-${y}`}><circle cx={x} cy={y as number} r="4.6" fill="url(#i-gold)" /><circle cx={x} cy={y as number} r="1.9" fill="#0b0d10" /><Txt x={x} y={ty as number} s={5} fill="#e5e7eb">{n}</Txt></g>
        )))}
        {[[7, 7], [W - 7, 7], [7, H - 7], [W - 7, H - 7]].map(([x, y]) => <g key={`${x}${y}`}><circle cx={x} cy={y} r="4.5" fill="url(#i-gold)" /><circle cx={x} cy={y} r="2.6" fill="#f1f5f9" /></g>)}
        <Txt x={111} y={107} s={6} fill="#cbd5e1">ESP32 DEVKIT V1</Txt>
        <rect x="222" y="31" width="29" height="72" rx="2" fill="#08090c" />
        <path d="M226 36 H246 V43 H232 V50 H246 V57 H232 V64 H246 V71 H232 V78 H246 V85 H232 V92 H246 V98 H226" fill="none" stroke="url(#i-gold)" strokeWidth="2.6" strokeLinejoin="round" />
        <Txt x={51} y={42} s={5} fill="#e5e7eb">EN</Txt><Txt x={57} y={98} s={5} fill="#e5e7eb">BOOT</Txt>
      </Top>
      {/* piezas de atrás hacia delante */}
      <Box x={-12} y={49} z={T} w={34} d={36} h={12} {...METAL} />
      <Face x={-12} y={85} z={T + 9}><rect x="6" y="2" width="20" height="6" rx="2" fill="#111827" /></Face>
      {[32, 88].map((y) => <g key={y}><Box x={28} y={y} z={T} w={18} d={15} h={5} {...METAL} /><Top z={T + 5}><circle cx="37" cy={y + 7.5} r="4.6" fill="#111827" /></Top></g>)}
      {[66, 75, 84, 93, 102].map((x) => <Box key={x} x={x} y={40} z={T} w={6} d={3} h={2.5} top="#c9a36a" left="#8a6a3c" right="#6b4f2a" />)}
      <Box x={66} y={54} z={T} w={28} d={28} h={5} {...CHIP} /><Top z={T + 5}><Txt x={80} y={70} s={5.4} fill="#9ca3af">CP2102</Txt></Top>
      <Box x={108} y={52} z={T} w={24} d={20} h={7} {...CHIP} /><Top z={T + 7}><Txt x={120} y={65} s={5.4} fill="#9ca3af">1117</Txt></Top>
      <Box x={100} y={85} z={T} w={10} d={6} h={3} top={busy ? "#60a5fa" : "#1e40af"} left="#1e40af" right="#1e3a8a" />
      {busy && <Top z={T + 4}><circle cx="105" cy="88" r="10" fill="#60a5fa" opacity=".45"><Blink dur=".6s" /></circle></Top>}
      <Box x={117} y={85} z={T} w={10} d={6} h={3} top="#ff8a8a" left="#dc2626" right="#991b1b" />
      <Box x={145} y={30} z={T} w={80} d={68} h={13} {...METAL} />
      <Top z={T + 13}>
        <rect x="150" y="35" width="70" height="58" rx="2" fill="none" stroke="#fff" strokeOpacity=".7" />
        <Txt x={185} y={60} s={6.5} fill="#475569">ESPRESSIF</Txt><Txt x={185} y={73} s={7} fill="#1f2937">ESP32-WROOM-32</Txt><Txt x={185} y={84} s={4.8} fill="#475569">Wi-Fi · BT · 240 MHz</Txt>
      </Top>
    </g>
  );
}

// ---------------------------------------------------------------- módulo SIM7080G
export function IsoSim7080({ state = "off" }: { state?: string }) {
  const led = state === "REGISTERED" ? "#22c55e" : state === "REJECTED" ? "#ef4444" : state === "off" || state === "DEREGISTERED" ? "#4b5563" : "#f59e0b";
  const working = state === "ATTACHING" || state === "AUTH" || state === "SECURITY";
  return (
    <g>
      <Top z={-14}><rect x="3" y="3" width="120" height="78" rx="10" fill="#1e1b4b" opacity=".14" /></Top>
      <Box x={0} y={0} w={120} d={78} h={6} top="url(#i-blue)" left="#1e40af" right="#172554" edge="#0f1b45" />
      <Top z={6}>{[10, 18, 26, 34, 42, 50, 58, 66].map((x) => <circle key={x} cx={x} cy="5" r="2.4" fill="url(#i-gold)" />)}<Txt x={104} y={72} s={5} fill="#bfdbfe">NET</Txt></Top>
      <Box x={84} y={10} z={6} w={28} d={24} h={3} top="#0f172a" left="#1e293b" right="#020617" />
      <Top z={9}><rect x="89" y="14" width="18" height="16" rx="1.5" fill="url(#i-gold)" /><rect x="94" y="19" width="8" height="6" fill="#f5d36b" /></Top>
      <Box x={12} y={14} z={6} w={62} d={52} h={11} {...METAL} />
      <Top z={17}><Txt x={43} y={34} s={9} fill="#1f2937">SIMCom</Txt><Txt x={43} y={46} s={8} fill="#374151">SIM7080G</Txt><Txt x={43} y={57} s={5} fill="#475569">Cat-M1 · NB-IoT</Txt></Top>
      <Top z={9}><circle cx="102" cy="48" r="5" fill="url(#i-gold)" /><circle cx="102" cy="48" r="2" fill="#111827" /></Top>
      <Box x={90} y={61} z={6} w={9} d={6} h={3} top={led} left={led} right={led} />
      {state === "REGISTERED" || working || state === "REJECTED" ? <Top z={10}><circle cx="94" cy="64" r="10" fill={led} opacity=".4">{working && <Blink dur=".7s" />}</circle></Top> : null}
    </g>
  );
}

// ---------------------------------------------------------------- sensores y actuadores
export function IsoDht22() {
  return (
    <g>
      <ellipse cx="6" cy="22" rx="34" ry="12" fill="url(#i-shadow)" />
      {[6, 16, 26].map((x) => <Box key={x} x={x - 17} y={-1} z={-18} w={2.4} d={2.4} h={18} top="#d1d5db" left="#cbd5e1" right="#6b7280" edge="none" />)}
      <Box x={-20} y={-8} w={40} d={16} h={56} top="#ffffff" left="#f1f5f9" right="#cbd5e1" edge="#94a3b8" />
      <Face x={-20} y={8} z={56}>
        {[0, 1, 2, 3, 4].map((r) => [0, 1, 2, 3].map((c) => <rect key={`${r}${c}`} x={6 + c * 8} y={6 + r * 7} width="4.5" height="4.5" rx="1" fill="#334155" />))}
        <Txt x={20} y={50} s={6.5} fill="#334155">DHT22</Txt>
      </Face>
    </g>
  );
}

/** HC-SR04 sobre el tanque, con los transductores hacia abajo. `reach`: hasta dónde bajan las ondas antes de rebotar. */
export function IsoHcsr04({ reach }: { reach: number }) {
  const eye = (x: number) => {
    const [cx, cy] = P(x, 0, 0);
    return (
      <g key={x} transform={`translate(${cx},${cy})`}>
        <path d={barrel(14, -20, 0)} fill="url(#i-metal)" stroke="#6b7280" />
        <Disc z={-20} r={14} fill="#cbd5e1" stroke="#6b7280" /><Disc z={-20} r={10} fill="#0f172a" /><Disc z={-20} r={5} fill="#334155" />
      </g>
    );
  };
  return (
    <g>
      {[0, 1, 2].map((i) => (
        <motion.ellipse key={`${i}-${Math.round(reach)}`} cx="0" rx="30" ry={30 * K} fill="none" stroke="#38bdf8" strokeWidth="1.8" initial={{ cy: 24, opacity: 0 }}
          animate={{ cy: [24, 24 + reach], opacity: [0, 0.85, 0] }} transition={{ duration: 0.5 + reach / 80, repeat: Infinity, delay: i * (0.17 + reach / 240), ease: "easeOut" }} />
      ))}
      {eye(-21)}{eye(21)}
      <Box x={-44} y={-13} w={88} d={26} h={5} top="url(#i-blue)" left="#1e40af" right="#172554" edge="#0f1b45" />
      <Top z={5}><Txt x={0} y={3} s={8} fill="#dbeafe">HC-SR04</Txt></Top>
      {[-12, -4, 4, 12].map((x) => <Box key={x} x={x - 1} y={-12} z={5} w={2} d={2} h={9} top="#d4a017" left="#d4a017" right="#8a6408" edge="none" />)}
    </g>
  );
}

/** Tanque cilíndrico; el nivel sube y baja suavemente y la superficie ondea. */
export function IsoTank({ level = 70, r = 46, h = 135 }: { level?: number; r?: number; h?: number }) {
  const z = 4 + (Math.max(0, Math.min(100, level)) / 100) * (h - 14);
  const spring = { type: "spring", stiffness: 60, damping: 16 } as const;
  return (
    <g>
      <Shadow r={r * 1.45} y={4} />
      <path d={barrel(r + 3, -8, 2)} fill="url(#i-metal)" stroke="#6b7280" /><Disc z={2} r={r + 3} fill="#cbd5e1" />
      <path d={barrel(r, 2, h)} fill="#0c4a6e" opacity=".1" />
      <motion.path initial={false} animate={{ d: barrel(r - 2, 4, z) }} transition={spring} fill="url(#i-water)" opacity=".88" />
      <motion.ellipse cx="0" rx={r - 2} ry={(r - 2) * K} initial={false} animate={{ cy: -z }} transition={spring} fill="#7dd3fc" stroke="#e0f2fe" />
      <motion.g initial={false} animate={{ y: -z }} transition={spring}>
        {[0, 1].map((i) => (
          <motion.ellipse key={i} cx="0" cy="0" fill="none" stroke="#e0f2fe" initial={{ rx: 6, ry: 6 * K, opacity: 0 }}
            animate={{ rx: [6, r - 8], ry: [6 * K, (r - 8) * K], opacity: [0, 0.8, 0] }} transition={{ duration: 3.2, delay: i * 1.6, repeat: Infinity, ease: "easeOut" }} />
        ))}
      </motion.g>
      <path d={barrel(r, 2, h)} fill="url(#i-glass)" stroke="#0369a1" strokeWidth="1.6" />
      {[25, 50, 75].map((p) => {
        const mz = 4 + (p / 100) * (h - 14);
        return <g key={p}><path d={`M${-r} ${-mz} A${r} ${r * K} 0 0 0 ${r} ${-mz}`} fill="none" stroke="#0c4a6e" strokeOpacity=".3" strokeDasharray="4 5" /><text x={r - 5} y={-mz + 2} fontSize="7" textAnchor="end" fill="#082f49">{p}%</text></g>;
      })}
      <Disc z={h} r={r} fill="none" stroke="url(#i-metal)" strokeWidth="5" />
    </g>
  );
}

/** Módulo relé de la bomba. */
export function IsoRelay({ on = false }: { on?: boolean }) {
  return (
    <g>
        <Top z={-12}><rect x="-27" y="-17" width="60" height="40" rx="8" fill="#1e1b4b" opacity=".14" /></Top>
        <Box x={-30} y={-20} w={60} d={40} h={5} top="url(#i-blue)" left="#1e40af" right="#172554" edge="#0f1b45" />
        <Box x={-24} y={-14} z={5} w={28} d={26} h={18} top="#334155" left="#1f2937" right="#0f172a" />
        <Top z={23}><Txt x={-10} y={1} s={5.5} fill="#cbd5e1">SRD-05VDC</Txt></Top>
        <Box x={14} y={-16} z={5} w={6} d={6} h={3} top={on ? "#4ade80" : "#14532d"} left="#166534" right="#14532d" />
        {on && <Top z={9}><circle cx="17" cy="-13" r="9" fill="#4ade80" opacity=".5" /></Top>}
        {[-10, 0, 10].map((y) => <Box key={y} x={14} y={y} z={5} w={14} d={8} h={9} top="#22c55e" left="#16a34a" right="#15803d" />)}
      </g>
  );
}

/** Bomba de agua: con la corriente puesta gira la turbina de la tapa. */
export function IsoPump({ on = false }: { on?: boolean }) {
  return (
    <g>
        <Shadow r={42} y={3} />
        <path d={barrel(27, 0, 34)} fill="url(#i-case)" stroke="#1e3a8a" /><Disc z={34} r={27} fill="#2563eb" stroke="#93c5fd" /><Disc z={34} r={20} fill="#0b2a6b" />
        <g transform={`translate(0,-34) scale(1,${K})`}>
          <motion.g animate={{ rotate: on ? 360 : 0 }} transition={{ duration: 0.7, repeat: on ? Infinity : 0, ease: "linear" }}>
            <circle r="18" fill="none" />{/* mantiene centrado el giro */}
            {[0, 60, 120, 180, 240, 300].map((a) => <path key={a} d="M0 0 q6 -7 1 -17" fill="none" stroke="#bfdbfe" strokeWidth="3.4" strokeLinecap="round" transform={`rotate(${a})`} />)}
          </motion.g>
          <circle r="4" fill="#e5e7eb" />
        </g>
        <path d="M-16 -39 q-4 -16 -18 -16" fill="none" stroke="#1d4ed8" strokeWidth="9" strokeLinecap="round" />
      </g>
  );
}

export function IsoLed({ on = false }: { on?: boolean }) {
  return (
    <g>
      <Shadow r={30} y={6} />
      <path d={barrel(17, -6, 2)} fill="#334155" /><Disc z={2} r={17} fill="#475569" />
      {on && <motion.circle cx="0" cy="-16" r="30" fill="url(#g-glow-red)" animate={{ opacity: [0.35, 1, 0.35], scale: [0.9, 1.12, 0.9] }} transition={{ duration: 0.9, repeat: Infinity, ease: "easeInOut" }} />}
      <path d="M-10 -3 V-18 A10 11 0 0 1 10 -18 V-3 A10 5 0 0 1 -10 -3 Z" fill={on ? "url(#g-red)" : "#7f1d1d"} stroke="#450a0a" />
      <path d="M-6 -19 q1 -5 5 -6" stroke="#fff" strokeWidth="1.8" opacity=".6" fill="none" strokeLinecap="round" />
    </g>
  );
}

// ---------------------------------------------------------------- planta y sonda de humedad
/** Número que se desliza hacia su objetivo (para deformar la geometría de la planta de forma continua). */
function useTween(target: number, duration = 0.9) {
  const [v, setV] = useState(target), cur = useRef(target);
  useEffect(() => animate(cur.current, target, { duration, ease: [...EASE], onUpdate: (x) => { cur.current = x; setV(x); } }).stop, [target, duration]);
  return v;
}
type P3 = [number, number, number];
function Leaf({ base, mid, tip, width, fill, wilt }: { base: P3; mid: P3; tip: P3; width: number; fill: string; wilt: number }) {
  const N = 18;
  const sp: Pt[] = Array.from({ length: N + 1 }, (_, i) => {
    const t = i / N, q = (k: 0 | 1 | 2) => (1 - t) ** 2 * base[k] + 2 * (1 - t) * t * mid[k] + t * t * tip[k];
    return P(q(0), q(1), q(2));
  });
  const chord = Math.hypot(sp[N][0] - sp[0][0], sp[N][1] - sp[0][1]);
  const left: Pt[] = [], right: Pt[] = [];
  sp.forEach(([x, y], i) => {
    const a = sp[Math.max(0, i - 4)], b = sp[Math.min(N, i + 4)], dx = b[0] - a[0], dy = b[1] - a[1], n = Math.hypot(dx, dy) || 1, t = i / N;
    const bend = Math.min(1, n / (chord * 0.3 + 1));   // en las curvas cerradas se afina para no cruzar los bordes
    const w = width * Math.sin(Math.PI * Math.min(1, t * 0.94 + 0.03)) ** 0.9 * (1 - t ** 2.4) * 1.15 * bend ** 2;
    left.push([x - (dy / n) * w, y + (dx / n) * w]); right.push([x + (dy / n) * w, y - (dx / n) * w]);
  });
  const outline = pts([...left, ...[...right].reverse()]);
  return (
    <g strokeLinejoin="round">
      <polygon points={outline} fill={fill} stroke="#0b4a2a" strokeWidth=".9" />
      <polygon points={pts([...left, ...[...sp].reverse()])} fill="#06371f" opacity=".22" />
      <polygon points={outline} fill="#b08a2e" opacity={wilt * 0.75} />
      <polyline points={pts(sp.slice(0, N - 1))} fill="none" stroke="#c8f7b0" strokeWidth="1.5" opacity={0.75 - wilt * 0.45} strokeLinecap="round" />
    </g>
  );
}
//              ángulo, radio, altura base, altura punta, ancho   (ordenadas de atrás hacia delante)
const LEAVES = [[200, 74, 112, 168, 19], [250, 40, 140, 232, 15], [160, 52, 128, 190, 17], [292, 60, 130, 214, 18], [340, 80, 108, 152, 20], [115, 78, 100, 128, 21], [70, 44, 122, 178, 16], [30, 76, 104, 134, 21]];

/** Maceta con planta y la sonda capacitiva clavada: se marchita y se recupera según la humedad. */
export function IsoPlant({ moisture = 50 }: { moisture?: number }) {
  const droop = useTween(Math.max(0, Math.min(1, (55 - moisture) / 35)));
  const wet = Math.max(0, Math.min(100, moisture)) / 100;
  const leaves = LEAVES.map(([ang, rad, z0, z1, w], i) => {
    const a = (ang * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a), out = 1 + droop * 0.18;
    const base: P3 = [c * 9, s * 9, z0 - droop * 14];
    const mid: P3 = [c * rad * 0.5, s * rad * 0.5, z1 + 2 - droop * (z1 - 108) * 0.6];
    const tip: P3 = [c * rad * 1.08 * out, s * rad * 1.08 * out, z1 - 6 - droop * (z1 - 62)];
    const [x0, y0] = P(0, 0, 86), [x1, y1] = P(base[0], base[1], base[2]);
    return (
      <g key={ang}>
        <path d={`M${x0} ${y0} L${x1} ${y1}`} stroke="#1d7a3d" strokeWidth="4.5" strokeLinecap="round" />
        <Leaf base={base} mid={mid} tip={tip} width={w} wilt={droop} fill={i < 5 ? "url(#i-leafB)" : "url(#i-leafA)"} />
      </g>
    );
  });
  const sway = (deg: number, duration: number) => ({
    animate: { rotate: [-deg, deg, -deg] }, transition: { duration, repeat: Infinity, ease: "easeInOut" as const }, style: { originX: 0.5, originY: 1 },
  });
  const calm = 1 - droop * 0.8;
  return (
    <g>
      <Shadow r={86} y={-2} />
      <path d={barrel(44, 8, 72, 58)} fill="url(#i-pot)" stroke="#6b2408" />
      <path d={barrel(63, 70, 88, 65)} fill="url(#i-rim)" stroke="#6b2408" />
      <Disc z={88} r={65} fill="url(#i-rim)" stroke="#6b2408" /><Disc z={88} r={56} fill="#7a2a0e" /><Disc z={86} r={54} fill="url(#i-soil)" />
      <motion.ellipse cx="0" cy={-86} rx="54" ry={54 * K} fill="#0c2433" initial={false} animate={{ opacity: wet * 0.5 }} transition={{ duration: 0.8, ease: EASE }} />
      {[[-30, 8, 3], [18, 22, 4], [34, -4, 2.5], [-8, 30, 2.2], [-22, -18, 3]].map(([x, y, r]) => { const [a, b] = P(x, y, 86); return <circle key={`${x}${y}`} cx={a} cy={b} r={r} fill="#c08a5a" opacity={0.85 - wet * 0.55} />; })}
      <motion.g {...sway(1.2 * calm, 4.6)}>{leaves.slice(0, 5)}</motion.g>
      <motion.g {...sway(1.8 * calm, 3.7)}>{leaves.slice(5)}</motion.g>
      {/* sonda capacitiva V1.2 */}
      <Box x={22} y={26} z={86} w={24} d={4} h={74} top="#1f7a4d" left="#1f7a4d" right="#0b3d27" edge="#062a1a" />
      <Face x={22} y={30} z={160}>
        <path d="M8 34 V70 M16 34 V70" stroke="#d4a017" strokeWidth="1.6" /><rect x="4" y="15" width="16" height="13" rx="2" fill="#111827" /><Txt x={12} y={24} s={5.5} fill="#cbd5e1">555</Txt>
      </Face>
      <Box x={24} y={25} z={160} w={20} d={6} h={10} top="#f8fafc" left="#e2e8f0" right="#94a3b8" edge="#64748b" />
    </g>
  );
}
