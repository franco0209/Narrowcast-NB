// Estado global del panel (núcleo, dispositivos MQTT, radio) y conexión en tiempo real.
import { useSyncExternalStore } from "react";
import { api, bus } from "./lib";

export interface Dev { online: boolean; seen: number | null; last: any; history: any[] }
export interface Toast { id: number; msg: string; kind: string }
interface State {
  core: { containers: any[]; subscribers: any[]; error: any };
  devices: Record<string, Dev>;
  radio: any;
  field?: any;
  events: string[];
  toasts: Toast[];
}

let state: State = { core: { containers: [], subscribers: [], error: null }, devices: {}, radio: { running: false }, events: [], toasts: [] };
const subs = new Set<() => void>();
export const getState = () => state;
export const setState = (p: Partial<State>) => { state = { ...state, ...p }; subs.forEach((f) => f()); };
export const useStore = <T,>(sel: (s: State) => T): T =>
  useSyncExternalStore((f) => { subs.add(f); return () => { subs.delete(f); }; }, () => sel(state));

// ---------------------------------------------------------------- avisos
let toastId = 0;
export function toast(msg: string, kind = "") {
  const id = ++toastId;
  setState({ toasts: [...state.toasts, { id, msg, kind }] });
  setTimeout(() => setState({ toasts: state.toasts.filter((t) => t.id !== id) }), 4500);
}
export const fail = (e: any) => toast(e?.message || String(e), "bad");

export const addEvent = (t: string) =>
  setState({ events: [new Date().toLocaleTimeString() + "  " + t, ...state.events].slice(0, 60) });

// ---------------------------------------------------------------- núcleo
export async function refreshCore() {
  try { setState({ core: await api("/api/core") }); } catch { /* sin núcleo */ }
}
export const cmap = (s: State = state): Record<string, string> => Object.fromEntries(s.core.containers.map((c: any) => [c.name, c.status]));
export const anyOnline = (s: State = state) => Object.values(s.devices).some((d) => d.online);
// Fuera del recuento del núcleo: el provisionador (corre una vez), los eNB (los enciende el panel o el campo) y el OAI del
// Laboratorio (solo corre mientras se usa el Laboratorio). Contarlos dejaba el núcleo en rojo con todo funcionando.
const HIDE = ["nb-subscriber-provisioner", "nb-enb-nbiot", "nb-enb", "nb-oai-lab"];
export const coreCounts = (s: State = state) => {
  const list = s.core.containers.filter((c: any) => !HIDE.includes(c.name));
  return { total: list.length, run: list.filter((c: any) => c.status === "running").length };
};

// ---------------------------------------------------------------- tiempo real (SSE)
let started = false;
export function startRealtime() {
  if (started) return;
  started = true;
  const pollField = async () => {
    try {
      const field = await api("/api/campo");
      if (!field.enabled) { setState({field}); return; }
      const active = field.job === "session";
      setState({field, radio: {running: field.tx, preparing: active && !field.tx, started: field.txStart, deadline: field.txStart + 120}});
      setTimeout(pollField, field.job ? 1000 : 4000);
    } catch {
      setState({field: {error: "No se pudo consultar el servicio de campo.", offline: true}, radio: {unknown: true}});
      setTimeout(pollField, 4000);
    }
  };
  pollField();
  refreshCore();
  setInterval(refreshCore, 5000);
  const es = new EventSource("/api/stream");
  es.onmessage = (m) => {
    const e = JSON.parse(m.data);
    if (e.type === "lab" || e.type === "lab_link" || e.type === "cap") return bus.emit(e.type, e);
    if (e.type === "subs") { bus.emit("subs"); refreshCore(); return; }
    if (e.type === "hello") { setState({ devices: e.devices, radio: state.field?.enabled ? state.radio : e.radio }); return; }
    if (e.type === "radio" && !state.field?.enabled) {
      setState({ radio: e.radio });
      if (e.reason) { addEvent("Radio: " + e.reason); toast("Radio: " + e.reason); }
      bus.emit("radio");
      return;
    }
    const devices = { ...state.devices };
    if (e.type === "telemetry") {
      const d = devices[e.device] || { online: true, last: {}, history: [], seen: null };
      const history = [...d.history, e.data].slice(-120);
      devices[e.device] = { ...d, online: true, seen: e.data.ts, last: e.data, history };
      const x = e.data;
      addEvent(`${e.device}: ` + (x.temp !== undefined ? `${x.temp} °C, ${x.hum} %, ` : x.nivel !== undefined ? `nivel ${x.nivel} %, batería ${x.bateria} %, ` : "") + `${x.rssi} dBm, LED ${x.led ? "ON" : "OFF"}`);
    } else if (e.type === "status") {
      const d = devices[e.device] || { online: false, last: {}, history: [], seen: null };
      devices[e.device] = { ...d, online: e.online, seen: e.seen };
      addEvent(`${e.device}: ${e.online ? "en línea" : "fuera de línea"}`);
    } else if (e.type === "cmd") addEvent(`→ ${e.device}: ${JSON.stringify(e.cmd)}`);
    setState({ devices });
  };
}
