// Diagrama de secuencia del testigo de red: una columna por componente y una flecha por paquete capturado en el puente
// Docker. Y la verificación: cada paso que el simulador dice haber dado se busca entre lo que de verdad cruzó la red.
import { useEffect, useMemo, useRef, useState } from "react";
import { Cap, CapInfo } from "./engine";

export const LANES: [string, string, string][] = [
  ["ue", "Nodo", "UE simulado"], ["enb", "OAI", "eNB"], ["mme", "MME", ""], ["hss", "HSS", ""], ["sgwc", "SGW-C", ""], ["sgwu", "SGW-U", ""],
  ["pgwc", "PGW-C", "SMF"], ["pgwu", "PGW-U", "UPF"], ["pcrf", "PCRF", ""], ["mosq", "Broker", "MQTT"], ["panel", "Celular", "panel"],
];
const X: Record<string, number> = Object.fromEntries(LANES.map(([id], i) => [id, ((i + 0.5) / LANES.length) * 100]));

/** Plano de cada paquete, para el color: radio simulada, señalización o datos de usuario. */
export const plane = (p: Cap) => (p.bad ? "bad" : p.proto === "Uu" && !p.name.startsWith("datos") ? "radio" : ["GTP-U", "MQTT"].includes(p.proto) || p.name.startsWith("datos") ? "user" : "ctrl");
const isTelemetry = (p: Cap) => /MQTT PUB(LISH|ACK)|TCP ACK/.test(p.name) && !/CONNECT|SUBSCRIBE/.test(p.name);

// ------------------------------------------------------------------------------------------- verificación
type Want = (p: Cap) => boolean;
const nasIs = (n: string): Want => (p) => p.iface === "S1-MME" && p.info?.nas === n;
const s1u = (re: RegExp, up: boolean): Want => (p) => p.iface === "S1-U" && re.test(p.name) && (up ? p.a === "enb" : p.b === "enb");
/** Qué paquete tiene que aparecer en la red para cada paso que anuncia el simulador. */
export const EXPECT: Record<string, [string, Want]> = {
  oai_rrc: ["Uu: RRCConnectionSetupComplete", (p) => p.proto === "Uu" && p.name.startsWith("RRCConnectionSetupComplete")],
  attach_req: ["S1-MME: Initial UE Message · Attach request", nasIs("Attach request")],
  auth_req: ["S1-MME: Authentication request", nasIs("Authentication request")],
  auth_resp: ["S1-MME: Authentication response", nasIs("Authentication response")],
  auth_fail_sent: ["S1-MME: Authentication failure", nasIs("Authentication failure")],
  auth_sync: ["S1-MME: Authentication failure", nasIs("Authentication failure")],
  auth_reject: ["S1-MME: Authentication reject", nasIs("Authentication reject")],
  attach_reject: ["S1-MME: Attach reject", nasIs("Attach reject")],
  smc: ["S1-MME: Security mode command", nasIs("Security mode command")],
  smc_complete: ["S1-MME: Security mode complete", nasIs("Security mode complete")],
  oai_ics: ["S1-MME: Initial Context Setup Request", (p) => p.iface === "S1-MME" && p.name.startsWith("Initial Context Setup Request")],
  ics_req: ["S1-MME: Initial Context Setup Request", (p) => p.iface === "S1-MME" && p.name.startsWith("Initial Context Setup Request")],
  oai_ue_cap: ["Uu: UECapabilityInformation", (p) => p.proto === "Uu" && p.name.startsWith("UECapabilityInformation")],
  oai_reconf: ["Uu: RRCConnectionReconfigurationComplete", (p) => p.proto === "Uu" && p.name.startsWith("RRCConnectionReconfigurationComplete")],
  oai_ics_resp: ["S1-MME: Initial Context Setup Response", (p) => p.iface === "S1-MME" && p.name.startsWith("Initial Context Setup Response")],
  attach_complete: ["S1-MME: Attach complete", nasIs("Attach complete")],
  emm_info: ["S1-MME: EMM information", nasIs("EMM information")],
  detach_req: ["S1-MME: Detach request", nasIs("Detach request")],
  mqtt_connect: ["S1-U: MQTT CONNECT", s1u(/MQTT CONNECT\b/, true)],
  mqtt_pub: ["S1-U: MQTT PUBLISH de subida", s1u(/MQTT PUBLISH/, true)],
  mqtt_rx: ["S1-U: MQTT PUBLISH de bajada", s1u(/MQTT PUBLISH/, false)],
  ping_tx: ["S1-U: ICMP echo request", s1u(/echo request/, true)],
  ping_rx: ["S1-U: ICMP echo reply", s1u(/echo reply/, false)],
};
/** Pasos que describen un paquete ya comprobado por otro paso (el Attach Accept viaja dentro del Initial Context Setup Request). */
const SHARED = new Set(["ics_req"]);
export type Proof = { state: "ok" | "miss" | "wait" | "nocap"; cap?: Cap; want: string };

/** Empareja cada paso del simulador con el paquete capturado más cercano en el tiempo (cada paquete se usa una vez). */
export function verify(rows: any[], caps: Cap[], info: CapInfo): Map<number, Proof> {
  const out = new Map<number, Proof>(), used = new Set<number>(), now = Date.now() / 1000;
  for (const e of [...rows].sort((a, b) => a.t - b.t)) {
    const x = EXPECT[e.stage];
    if (!x) continue;
    const [want, ok] = x;
    let best: Cap | undefined, bd = 1e9;
    for (const p of caps) {
      const d = p.t - e.t;
      if (d < -3 || d > 12 || (used.has(p.seq) && !SHARED.has(e.stage)) || !ok(p)) continue;
      if (Math.abs(d) < bd) { bd = Math.abs(d); best = p; }
    }
    if (best) { if (!SHARED.has(e.stage)) used.add(best.seq); out.set(e.seq, { state: "ok", cap: best, want }); continue; }
    const covered = info.since !== null && info.since <= e.t && (info.running || caps.some((p) => p.t >= e.t));
    out.set(e.seq, { state: !covered ? "nocap" : now - e.t < 12 ? "wait" : "miss", want });
  }
  return out;
}

export function ProofTag({ pr, onCap }: { pr?: Proof; onCap: (seq: number) => void }) {
  if (!pr) return <span className="pf none" />;
  if (pr.state === "ok") return <button className="pf ok" title={`Visto en la red: ${pr.cap!.name} (trama ${pr.cap!.frame})`} onClick={(e) => { e.stopPropagation(); onCap(pr.cap!.seq); }}>✓ {pr.cap!.iface} #{pr.cap!.frame}</button>;
  if (pr.state === "wait") return <span className="pf wait" title={`Buscando: ${pr.want}`}>…</span>;
  if (pr.state === "nocap") return <span className="pf none" title="El testigo de red no estaba escuchando en ese momento">sin captura</span>;
  return <span className="pf miss" title={`Se esperaba ${pr.want} y no apareció en la red`}>✗ no visto</span>;
}

// ------------------------------------------------------------------------------------------- diagrama
const fmt = (t: number) => { const d = new Date(t * 1000); return d.toLocaleTimeString([], { hour12: false }) + "." + String(d.getMilliseconds()).padStart(3, "0"); };

export function Ladder({ caps, sel, matched, onSelect, hideKeep, hideTel }: {
  caps: Cap[]; sel: number | null; matched: Set<number>; onSelect: (seq: number) => void; hideKeep: boolean; hideTel: boolean;
}) {
  const box = useRef<HTMLDivElement>(null), stick = useRef(true);
  const [hover, setHover] = useState<string[]>([]);
  const shown = useMemo(() => caps.filter((p) => !(hideKeep && p.keep) && !(hideTel && isTelemetry(p))).slice(-500), [caps, hideKeep, hideTel]);
  useEffect(() => { const b = box.current; if (b && stick.current) b.scrollTop = b.scrollHeight; }, [shown.length]);
  useEffect(() => {                                       // al elegir un paquete desde la traza, se lleva a la vista
    if (sel === null) return;
    box.current?.querySelector(`[data-seq="${sel}"]`)?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [sel]);
  return (
    <div className="ladder">
      <div className="ld-head">
        <span className="ld-tc">hora</span><span className="ld-ic">interfaz</span>
        <div className="ld-lanes">{LANES.map(([id, t, s]) => <div key={id} className={`ld-lane${hover.includes(id) ? " hov" : ""}`} style={{ left: `${X[id]}%` }}><b>{t}</b>{s && <small>{s}</small>}</div>)}</div>
      </div>
      <div className="ld-body" ref={box} onScroll={(e) => { const b = e.currentTarget; stick.current = b.scrollHeight - b.scrollTop - b.clientHeight < 40; }}>
        {!shown.length && <div className="ld-empty muted">Todavía no ha pasado nada por la red. Registra el nodo: cada mensaje que cruce de un componente a otro aparecerá aquí como una flecha.</div>}
        {shown.map((p, i) => {
          const gap = i > 0 ? p.t - shown[i - 1].t : 0, x1 = X[p.a], x2 = X[p.b], l = Math.min(x1, x2), w = Math.abs(x2 - x1);
          return (
            <div key={p.seq}>
              {gap > 3 && <div className="ld-gap">+{gap < 90 ? gap.toFixed(1) + " s" : Math.round(gap / 60) + " min"}</div>}
              <div data-seq={p.seq} className={`ld-row ${plane(p)}${p.keep ? " keep" : ""}${sel === p.seq ? " sel" : ""}${matched.has(p.seq) ? " proof" : ""}`}
                onClick={() => onSelect(p.seq)} onMouseEnter={() => setHover([p.a, p.b])} onMouseLeave={() => setHover([])}
                title={`${p.iface} · ${p.name} · trama ${p.frame}`}>
                <span className="ld-tc">{fmt(p.t)}</span><span className="ld-ic">{p.iface}</span>
                <div className="ld-lanes">
                  <div className={`ld-arrow ${x2 >= x1 ? "r" : "l"}`} style={{ left: `${l}%`, width: `${w}%` }}><span>{p.name.replace(/^GTP-U · /, "")}</span></div>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
