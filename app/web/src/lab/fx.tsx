// Efectos del nodo ligados a eventos reales: pulsos por los cables, datos por la UART, ondas de radio y riego.
import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { EASE } from "./art";

/** Devuelve la marca `key` durante `ms` después de que cambie (no al montar); si no, null. */
export function useBurst<T>(key: T, ms = 1600): T | null {
  const [on, setOn] = useState<T | null>(null);
  const prev = useRef(key);
  useEffect(() => {
    if (prev.current === key) return;
    prev.current = key; setOn(() => key);
  }, [key]);
  useEffect(() => { if (on == null) return; const t = setTimeout(() => setOn(null), ms); return () => clearTimeout(t); }, [on, ms]);
  return on;
}

/** Cable con corriente de datos. `toBoard`: el dato viaja hacia el ESP32 (el trazo empieza en la placa). */
export function Cable({ d, color, active, toBoard = false }: { d: string; color: string; active: boolean; toBoard?: boolean }) {
  return (
    <g fill="none" strokeLinecap="round">
      <motion.path d={d} stroke={color} initial={false} animate={{ opacity: active ? 1 : 0.5, strokeWidth: active ? 3.4 : 2.2 }} transition={{ duration: 0.25, ease: EASE }} />
      {active && <motion.path d={d} stroke="#fff" strokeWidth="1.6" strokeDasharray="3 9" initial={{ opacity: 0, strokeDashoffset: 0 }}
        animate={{ opacity: 0.9, strokeDashoffset: toBoard ? 48 : -48 }} transition={{ opacity: { duration: 0.2 }, strokeDashoffset: { duration: 1.2, repeat: Infinity, ease: "linear" } }} />}
    </g>
  );
}

/** Tres «bytes» que cruzan la UART de `from` a `to`. */
export function Bytes({ from, to }: { from: number[]; to: number[] }) {
  return (
    <g>{[0, 1, 2].map((i) => (
      <motion.rect key={i} width="8" height="8" rx="2" fill="#a78bfa" initial={{ x: from[0] - 4, y: from[1] - 4, opacity: 0 }}
        animate={{ x: to[0] - 4, y: to[1] - 4, opacity: [0, 1, 1, 0] }} transition={{ duration: 0.7, delay: i * 0.14, ease: "easeInOut" }} />
    ))}</g>
  );
}

/** Anillos que salen de la antena (transmisión) o llegan a ella (recepción). */
export function RadioWaves({ x, y, incoming = false }: { x: number; y: number; incoming?: boolean }) {
  return (
    <g fill="none" stroke="var(--radio)" strokeWidth="2">{[0, 1, 2].map((i) => (
      <motion.circle key={i} cx={x} cy={y} initial={{ r: incoming ? 32 : 4, opacity: 0 }}
        animate={{ r: incoming ? 4 : 32, opacity: [0, 0.9, 0] }} transition={{ duration: 1, delay: i * 0.22, ease: "easeOut" }} />
    ))}</g>
  );
}

/** Manguera que se llena de la bomba a la maceta y gotas que caen mientras riega. */
export function Watering({ d, x, y }: { d: string; x: number; y: number }) {
  return (
    <motion.g initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.3 }}>
      <motion.path d={d} fill="none" stroke="#0369a1" strokeWidth="6" strokeLinecap="round" initial={{ pathLength: 0 } as any} animate={{ pathLength: 1 } as any} transition={{ duration: 0.6, ease: EASE }} />
      <motion.path d={d} fill="none" stroke="#7dd3fc" strokeWidth="2.4" strokeDasharray="5 9" initial={{ opacity: 0, strokeDashoffset: 0 }}
        animate={{ opacity: 1, strokeDashoffset: -56 }} transition={{ opacity: { delay: 0.6 }, strokeDashoffset: { duration: 1.1, repeat: Infinity, ease: "linear" } }} />
      {[-12, 2, 14, -4].map((dx, i) => (
        <motion.circle key={i} cx={x + dx} r="2.6" fill="#38bdf8" initial={{ cy: y, opacity: 0 }}
          animate={{ cy: [y, y + 58], opacity: [0, 1, 0] }} transition={{ duration: 0.7, delay: 0.6 + i * 0.17, repeat: Infinity, ease: "easeIn" }} />
      ))}
    </motion.g>
  );
}
