// Detalle del UE: código C del firmware del ESP32 (con la función en ejecución resaltada), el nodo con sus sensores y actuadores
// (interactivos: la mano frente al ultrasónico, el suelo seco, el tanque…) y el módulo NB-IoT con su SIM y la consola de comandos AT.
import { useEffect, useMemo, useRef, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { Bytes, Cable, RadioWaves, Watering, useBurst } from "../fx";
import { ArtDefs, Hand } from "../art";
import { IsoDefs, IsoDht22, IsoEsp32, IsoHcsr04, IsoLed, IsoPlant, IsoPump, IsoRelay, IsoSim7080, IsoTank } from "../iso";
import { Room } from "../room";
import { api } from "../../lib";
import { fail } from "../../store";
import { NodeSnap, RadioSnap, SimCard } from "../engine";
import { ceName } from "./RadioCard";
import { Frame } from "./Frame";
import type { Part } from "./Overview";
import { runScenario } from "../actions";

// ---------------------------------------------------------------- código C con colores
const KW = /\b(void|int|float|bool|char|const|struct|static|long|uint32_t|if|else|return|true|false|for|while)\b/;
const TOK = new RegExp(`(\\/\\/.*$)|(#\\w+)|("(?:[^"\\\\]|\\\\.)*")|(\\b\\d+(?:\\.\\d+)?\\b)|${KW.source}|(\\b[A-Z_][A-Z0-9_]{2,}\\b)`, "g");
function hl(line: string) {
  const out: React.ReactNode[] = []; let last = 0, m: RegExpExecArray | null; TOK.lastIndex = 0;
  while ((m = TOK.exec(line))) {
    if (m.index > last) out.push(line.slice(last, m.index));
    const cls = m[1] ? "c-cm" : m[2] ? "c-pp" : m[3] ? "c-st" : m[4] ? "c-nu" : m[5] ? "c-kw" : "c-mc";
    out.push(<span key={m.index} className={cls}>{m[0]}</span>); last = m.index + m[0].length;
  }
  out.push(line.slice(last));
  return out;
}
/** Rango de líneas de cada función (por nombre) y líneas que la llaman, para resaltar lo que se está ejecutando. */
function fnRanges(lines: string[]) {
  const r: Record<string, [number, number]> = {};
  lines.forEach((ln, i) => {
    const m = /^(?:void|float|int|bool|struct \w+)\s+(\w+)\s*\(.*\)\s*\{/.exec(ln);
    if (m) { let j = i; while (j < lines.length && lines[j] !== "}") j++; r[m[1]] = [i, j]; }
  });
  return r;
}

function Firmware({ node }: { node: NodeSnap }) {
  const [code, setCode] = useState<string[]>([]);
  const boxRef = useRef<HTMLDivElement>(null);
  useEffect(() => { fetch("/api/lab/node/firmware").then((r) => r.text()).then((t) => setCode(t.split("\n"))).catch(() => {}); }, []);
  const ranges = useMemo(() => fnRanges(code), [code]);
  const last = node.fw[node.fw.length - 1];
  const fresh = last && Date.now() / 1000 - last.t < 3.2;
  const act = fresh ? last.fn : "";
  const [a, b] = ranges[act] || [-1, -1];
  const callLines = new Set<number>(); if (act && a < 0) code.forEach((l, i) => { if (l.includes(act + "(") && !/^(void|float|int|bool)/.test(l)) callLines.add(i); });
  useEffect(() => { const box = boxRef.current, el = box?.querySelector(".ln.on") as HTMLElement | null; if (box && el) box.scrollTo({ top: Math.max(0, el.offsetTop - 60), behavior: "smooth" }); }, [act, a]);
  return (
    <details className="card fw-card fold">
      <summary className="card-h"><div><h2>Firmware del ESP32</h2><span className="muted small">riego-nbiot.ino · C++ (Arduino), para docencia. Aquí lo imita un programa Python con las mismas funciones.</span></div></summary>
      <div className="fw-now">{fresh ? <><i className="dot-live" /> ejecutando <b>{act}()</b> — {last.text}</> : <span className="muted">en espera (el firmware corre cada segundo: lee sensores, decide y reporta)</span>}</div>
      <div className="code" ref={boxRef}>
        {code.map((l, i) => {
          const on = (i >= a && i <= b && a >= 0) || callLines.has(i);
          return <div key={i} className={`ln${on ? " on" : ""}`}><span className="no">{i + 1}</span><code>{hl(l) || " "}</code></div>;
        })}
      </div>
    </details>
  );
}

// ---------------------------------------------------------------- entorno del nodo (controles) y cableado
function Slider({ label, unit, min, max, step = 1, value, onChange, hint }: { label: string; unit: string; min: number; max: number; step?: number; value: number; onChange: (v: number) => void; hint?: string }) {
  return (
    <label className="env-s"><span>{label} <b>{value.toFixed(step < 1 ? 1 : 0)} {unit}</b></span>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(+e.target.value)} />{hint && <small className="muted">{hint}</small>}</label>
  );
}

function Hardware({ node }: { node: NodeSnap }) {
  const hw = node.hw, [loc, setLoc] = useState<Record<string, number>>({}), timer = useRef<any>(null);
  const val = (k: string, v: number) => (k in loc ? loc[k] : v);
  const send = (k: string, v: number) => {
    setLoc((l) => ({ ...l, [k]: v })); clearTimeout(timer.current);
    timer.current = setTimeout(() => api(`/api/lab/node/env?${k}=${v}`, { method: "POST" }).catch(fail).finally(() => setLoc((l) => { const n = { ...l }; delete n[k]; return n; })), 120);
  };
  const reg = node.state === "REGISTERED";
  const handY = hw.hand == null ? -60 : 284 + (hw.hand / 30) * 44;
  const echoReach = hw.hand == null ? 76 : Math.max(8, Math.min(76, handY - 270));
  // Eventos del firmware que usan la UART; el módulo además transmite o recibe por radio.
  const io = [...node.fw].reverse().find((f) => /^(modem|publishTelemetry|onMqtt)/.test(f.fn));
  const burst = useBurst(io ? `${io.t}|${io.fn}` : "");
  const incoming = !!burst?.endsWith("|onMqtt");
  // Cada sensor ilumina su cable cuando cambia su lectura.
  const soilRead = useBurst(Math.round(hw.soil)) != null;
  const dhtRead = useBurst(`${hw.temp.toFixed(1)}|${Math.round(hw.hum)}`) != null;
  const distRead = useBurst(hw.dist.toFixed(0)) != null;
  return (
    <div className="card hw-card">
      <div className="card-h"><div><h2>El nodo y su entorno</h2><span className="muted small">Mueve el entorno y mira cómo reacciona el firmware (y el celular del núcleo).</span></div>
        <span className={`pill ${hw.alarm ? "hot" : "on"}`}><span className="dot" />{hw.alarm ? "ALARMA" : "normal"}</span></div>
      <svg viewBox="0 0 620 520" className="dg ue-hw" role="img" aria-label="Nodo de riego con sensores y actuadores">
        <ArtDefs /><IsoDefs />
        <clipPath id="ue-scene"><rect x="0" y="0" width="620" height="520" rx="14" /></clipPath>
        <rect x="0" y="0" width="620" height="520" rx="14" fill="var(--card2)" />
        <g clipPath="url(#ue-scene)"><Room /></g>
        {/* cables: [trazo, color, activo, hacia la placa] */}
        {([["M142,185 C 70,215 62,300 89,390", "#22c55e", soilRead, true], ["M350,215 C 385,245 405,250 436,230", "#f59e0b", dhtRead, true], ["M340,236 C 420,262 470,205 546,232", "#38bdf8", distRead || hw.hand != null, true], ["M290,257 C 308,268 330,270 354,262", "#a78bfa", hw.pump, false], ["M232,238 C 232,280 270,300 312,296", "#ef4444", hw.alarm, false], ["M396,272 C 420,330 470,360 438,424", "#64748b", hw.pump, false]] as const).map(([d, c, on, inp]) => (
          <Cable key={c + d} d={d} color={c} active={on} toBoard={inp} />
        ))}
        {/* sobre la mesa: módulo, antena, ESP32, DHT22, relé y LED */}
        <path d="M262,166 L292,118" className="wire uart" />
        <g transform="translate(313,72) scale(.75)"><IsoSim7080 state={node.state} /></g>
        <path d="M350,128 C 372,160 404,166 420,152" fill="none" stroke="#475569" strokeWidth="2.4" strokeLinecap="round" />
        <ellipse cx="420" cy="154" rx="10" ry="5" fill="#334155" /><rect x="416" y="102" width="8" height="52" rx="4" fill="#475569" /><circle cx="420" cy="102" r="3.5" fill="var(--radio)" />
        {burst && <RadioWaves key={`rf${burst}`} x={420} y={102} incoming={incoming} />}
        <g transform="translate(209,133) scale(.68)"><IsoEsp32 busy={reg} /></g>
        {burst && <Bytes key={`uart${burst}`} from={incoming ? [292, 118] : [262, 166]} to={incoming ? [262, 166] : [292, 118]} />}
        <g transform="translate(441,212)"><IsoDht22 /></g>
        <g transform="translate(380,262) scale(.9)"><IsoRelay on={hw.pump} /></g>
        <g transform="translate(327,296) scale(.75)"><IsoLed on={hw.alarm} /></g>
        {/* en el suelo: planta, bomba y tanque con su sensor */}
        <g transform="translate(86,490) scale(.72)"><IsoPlant moisture={hw.soil} /></g>
        <g transform="translate(425,450)"><IsoPump on={hw.pump} /></g>
        <g transform="translate(558,464)"><IsoTank level={hw.tank} h={128} /></g>
        <path d="M606,456 V236 H590" fill="none" stroke="#94a3b8" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
        <g transform="translate(552,238)"><IsoHcsr04 reach={echoReach} /></g>
        <AnimatePresence>{hw.hand != null && (
          <g transform="translate(560,0)">
            <motion.g initial={{ opacity: 0, x: 46, y: handY }} animate={{ opacity: 1, x: 0, y: handY }} exit={{ opacity: 0, x: 46 }} transition={{ type: "spring", stiffness: 220, damping: 22 }}><g transform="scale(.8)"><Hand /></g></motion.g>
          </g>
        )}</AnimatePresence>
        <AnimatePresence>{hw.pump && <Watering d="M391,395 C 350,318 190,290 104,348" x={100} y={352} />}</AnimatePresence>
        {/* rótulos */}
        <text x="62" y="214" textAnchor="middle" className="cap">ESP32 · 3,3 V</text>
        <text x="336" y="44" textAnchor="middle" className="cap">{node.ip ? `IP ${node.ip}` : "sin IP"}</text>
        <text x="336" y="57" textAnchor="middle" className="cap s">única IP del nodo</text>
        <text x="222" y="112" textAnchor="middle" className="cap s">UART2 · comandos AT</text>
        <text x="434" y="94" className="cap s">antena → Uu</text>
        <text x="532" y="180" textAnchor="middle" className="cap">DHT22 · {hw.temp.toFixed(1)} °C / {hw.hum.toFixed(0)} %</text>
        <text x="456" y="262" textAnchor="middle" className="cap s">relé · {hw.pump ? "ON" : "apagado"}</text>
        <text x="345" y="309" className="cap s">LED alarma</text>
        <text x="425" y="494" textAnchor="middle" className="cap">bomba · {hw.pump ? "ON" : "apagada"}</text>
        <text x="86" y="512" textAnchor="middle" className="cap">humedad de suelo · {hw.soil.toFixed(0)} %</text>
        <text x="552" y="512" textAnchor="middle" className="cap">tanque {hw.tank.toFixed(0)} % · {hw.dist.toFixed(1)} cm</text>
        {hw.hand != null && <text x="478" y={handY + 4} textAnchor="middle" className="cap hand-t">mano a {hw.hand.toFixed(1)} cm</text>}
        {hw.alarm && hw.alarm_why && <text x="260" y="512" textAnchor="middle" className="cap bad-t">⚠ {hw.alarm_why}</text>}
      </svg>
      <div className="env-grid">
        <Slider label="Humedad del suelo" unit="%" min={0} max={100} value={val("soil", hw.soil)} onChange={(v) => send("soil", v)} hint="Clava la sonda en tierra seca o húmeda" />
        <Slider label="Temperatura del aire" unit="°C" min={5} max={45} step={0.5} value={val("temp", hw.temp)} onChange={(v) => send("temp", v)} hint="Más calor = el suelo se seca más rápido" />
        <Slider label="Agua en el tanque" unit="%" min={0} max={100} value={val("tank", hw.tank)} onChange={(v) => send("tank", v)} hint="Llena o vacía el tanque" />
        <Slider label="Mano frente al ultrasónico" unit="cm" min={0} max={30} step={0.5} value={val("hand", hw.hand ?? 0)} onChange={(v) => send("hand", v)} hint="0 = sin mano · < 3 cm tapa el sensor y salta la alarma" />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- módulo NB-IoT, SIM y consola AT
// Las tres pruebas de SIM. Los datos de cada tarjeta (IMSI, K, OPc y lo que guarda el HSS) llegan de simlab.
const SIMS = [
  { sc: "registrar", key: "legitima", tab: "SIM legítima", ok: true, auth: "Milenage mutua correcta", result: "Registrado",
    why: "IMSI, K y OPc coinciden con el HSS: el Attach debe completarse." },
  { sc: "clon", key: "clonada", tab: "SIM clonada", ok: false, auth: "falla: MAC failure", result: "Rechazado",
    why: "Copió el IMSI pero no conoce la clave K: la SIM no reconoce el reto de la red y el registro no avanza." },
  { sc: "intruso", key: "intruso", tab: "Intruso", ok: false, auth: "no llega a iniciarse", result: "Rechazado",
    why: "Su IMSI no está en el HSS: el MME responde con Attach Reject." },
];

/** Elegir una prueba solo muestra sus datos; la prueba arranca con el botón de abajo. */
function SimTests({ node, busy, sims }: { node: NodeSnap; busy: boolean; sims?: Record<string, SimCard> }) {
  const [view, setView] = useState<string | null>(null);
  const t = SIMS.find((x) => x.key === (view ?? node.sim)) || SIMS[0];
  const card = sims?.[t.key];
  const missing = t.key !== "intruso" && !!card && !card.hss;
  const noHss = t.key === "intruso" ? "sin registro" : "sin alta: pulsa «Preparar»";
  const ip = !t.ok ? "ninguna" : node.sim === t.key && node.ip ? node.ip : "se asigna al registrarse";
  // En rojo, el valor de la SIM que no coincide con el del HSS.
  const key = (k: "k" | "opc") => <td className={`hex${card?.hss && card.hss[k].toUpperCase() !== card[k].toUpperCase() ? " bad-t" : ""}`}>{card?.[k] ?? "—"}</td>;
  return (
    <>
      <label className="lbl">Pruebas de SIM · elige una para ver sus datos</label>
      <div className="sim-sel" role="tablist">{SIMS.map((x) => <button key={x.key} role="tab" aria-selected={t.key === x.key} className={`btn secondary sm${t.key === x.key ? " sel" : ""}`} onClick={() => setView(x.key)}>{x.tab}</button>)}</div>
      <div className="sim-detail" role="tabpanel">
        <table className="kv"><tbody>
          <tr><th>IMSI</th><td>{card?.imsi ?? "—"}</td></tr>
          <tr><th>K de la SIM</th>{key("k")}</tr><tr><th>OPc de la SIM</th>{key("opc")}</tr>
          <tr><th>K en el HSS</th><td className="hex">{card?.hss?.k.toUpperCase() ?? noHss}</td></tr>
          <tr><th>OPc en el HSS</th><td className="hex">{card?.hss?.opc.toUpperCase() ?? noHss}</td></tr>
          <tr><th>Autenticación</th><td>{t.auth}</td></tr>
          <tr><th>IP (APN internet)</th><td>{ip}</td></tr>
          <tr><th>Resultado esperado</th><td className={t.ok ? "ok-t" : "bad-t"}><b>{t.result}</b></td></tr>
        </tbody></table>
        <p className="muted small">{t.why}</p>
        <button className="btn sim-run" disabled={busy || missing} onClick={() => runScenario(t.sc)}>{busy ? "Hay una operación en curso…" : "Insertar SIM y correr prueba"}</button>
        <p className="muted small">Reinicia OAI y tarda ~45 s.</p>
      </div>
    </>
  );
}

function Module({ node, busy, radio, sims }: { node: NodeSnap; busy: boolean; radio?: RadioSnap; sims?: Record<string, SimCard> }) {
  const con = useRef<HTMLDivElement>(null);
  useEffect(() => { if (con.current) con.current.scrollTop = con.current.scrollHeight; }, [node.at.length]);
  const ST: Record<string, string> = { DEREGISTERED: "sin conexión", ATTACHING: "registrándose…", AUTH: "autenticando…", SECURITY: "seguridad NAS…", REGISTERED: "registrado", REJECTED: "RECHAZADO" };
  const cls = node.state === "REGISTERED" ? "on" : node.state === "REJECTED" ? "hot" : "off";
  return (
    <div className="ue-side">
      <div className="card">
        <div className="card-h"><h2>Módulo SIM7080G y SIM</h2><span className={`pill ${cls}`}><span className="dot" />{ST[node.state] || node.state}</span></div>
        <table className="kv"><tbody>
          <tr><th>IMSI</th><td>{node.imsi}</td></tr><tr><th>IP (APN internet)</th><td>{node.ip || "—"}</td></tr>
          <tr><th>MQTT</th><td>{node.mqtt ? "conectado al broker" : "sin sesión"}</td></tr>
          {radio && <tr><th>Señal (RSRP, modelada)</th><td className={radio.link.coverage ? "" : "bad-t"}>{radio.link.rsrp_dbm} dBm · {ceName(radio.link.ce)} · a {radio.link.dist_m >= 1000 ? (radio.link.dist_m / 1000).toFixed(1) + " km" : radio.link.dist_m + " m"} en B{radio.link.band}</td></tr>}
          {node.reason && <tr><th>Motivo</th><td className="bad-t">{node.reason}</td></tr>}
        </tbody></table>
        <SimTests node={node} busy={busy} sims={sims} />
      </div>
      <details className="card fold">
        <summary className="card-h"><h2>Consola AT</h2><span className="muted small">ESP32 ⇄ módulo por UART · {node.at.length} órdenes</span></summary>
        <div className="at-con" ref={con}>
          {node.at.length === 0 && <span className="muted">Sin actividad: registra el nodo para ver cómo el ESP32 configura el módulo.</span>}
          {node.at.map((a, i) => <div key={i} className={a.ok ? "" : "bad-t"}><span className="at-c">&gt; {a.cmd}</span>{a.resp && <span className="at-r">{a.resp}</span>}</div>)}
        </div>
      </details>
      <div className="card">
        <div className="card-h"><h2>Configuración del firmware</h2></div>
        <table className="kv"><tbody>
          <tr><th>Modo de riego</th><td>{node.cfg.auto ? "automático" : "manual (manda el celular)"}</td></tr>
          <tr><th>Enciende bomba bajo</th><td>{node.cfg.soil_low} % de suelo</td></tr><tr><th>La apaga sobre</th><td>{node.cfg.soil_high} %</td></tr>
          <tr><th>Bloqueo por tanque</th><td>bajo {node.cfg.tank_min} %</td></tr><tr><th>Reporta cada</th><td>{node.cfg.interval_s} s</td></tr>
        </tbody></table>
        <p className="muted small">Estos valores los cambia el celular del núcleo por MQTT.</p>
      </div>
    </div>
  );
}

export default function UEView({ node, busy, radio, sims, onBack, onOpen }: { node: NodeSnap; busy: boolean; radio?: RadioSnap; sims?: Record<string, SimCard>; onBack: () => void; onOpen: (p: Part) => void }) {
  return (
    <MotionConfig reducedMotion="user">
    <Frame title="UE · nodo de riego inteligente" sub="ESP32 + módulo NB-IoT SIM7080G con sensores y bomba" onBack={onBack} onOpen={onOpen}
      right={[{ label: "Uu", sub: "radio NB-IoT", kind: "radio", to: "ran" }]}>
      <div className="ue-grid"><div className="ue-main"><Hardware node={node} /><Firmware node={node} /></div><Module node={node} busy={busy} radio={radio} sims={sims} /></div>
    </Frame>
    </MotionConfig>
  );
}
