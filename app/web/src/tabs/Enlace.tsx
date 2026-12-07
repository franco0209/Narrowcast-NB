// Enlace IoT: el ESP32 y su módulo, su conexión con la red (UE) y con el broker MQTT, y toda la telemetría que llega.
// Reutiliza, sin modificarlas, las ilustraciones y animaciones del Laboratorio.
import { useEffect, useState } from "react";
import { Card } from "../components/ui";
import { ArtDefs, Esp32Board, PhoneIcon, ServerUnit, Sim7080 } from "../lab/art";
import { Bytes, Cable, RadioWaves, useBurst } from "../lab/fx";
import { api, fmtDur } from "../lib";
import { fail, toast, useStore, type Dev } from "../store";

const LAB_NODE = "riego-01";           // nodo del Laboratorio: no es hardware
// SIM que solo existen en simulación: srsUE de .env, nodo del Laboratorio, sus versiones antiguas y su «intruso»
const SIMULATED = ["001010000000001", "001010000010001", "001010000010002", "001010000010003", "001010000019999"];
const kindOf = (id: string, d: Dev) => (id === LAB_NODE ? "laboratorio" : d.last?.sim ? "simulado" : "físico");

const NAMES: Record<string, [string, string]> = {
  temp: ["Temperatura", "°C"], hum: ["Humedad", "%"], rssi: ["Señal", "dBm"], soil: ["Humedad del suelo", "%"], tank: ["Tanque", "%"],
  csq: ["Calidad de señal (CSQ)", ""], rsrp: ["RSRP", "dBm"], interval_s: ["Intervalo de envío", "s"], led: ["LED", ""], pump: ["Bomba", ""],
};
const show = (v: unknown) => (typeof v === "boolean" ? (v ? "encendido" : "apagado") : typeof v === "object" ? JSON.stringify(v) : String(v));

function Spark({ values }: { values: number[] }) {
  if (values.length < 2) return <svg viewBox="0 0 100 40" aria-hidden="true" />;
  const mn = Math.min(...values), mx = Math.max(...values), span = mx - mn || 1;
  const pts = values.map((v, i) => `${(i / (values.length - 1)) * 100},${36 - ((v - mn) / span) * 32}`).join(" ");
  return <svg viewBox="0 0 100 40" preserveAspectRatio="none" role="img" aria-label={`entre ${mn} y ${mx}`}><polyline points={pts} /></svg>;
}

function Scene({ d, online, broker, sent }: { d?: Dev; online: boolean; broker: boolean; sent: number }) {
  const up = useBurst(d?.seen ?? 0, 2000);      // llegó telemetría
  const down = useBurst(sent, 2000);            // se envió una orden
  return (
    <svg className="link-svg" viewBox="0 0 1000 250" role="img" aria-label="ESP32, módulo NB-IoT, broker MQTT y panel">
      <ArtDefs />
      <Cable d="M200,110 H300" color="#a78bfa" active={up !== null || down !== null} toBoard={down !== null && up === null} />
      <path className={`air ${online ? "on" : ""}`} d="M420,110 H640" />
      <Cable d="M760,110 H870" color="var(--user)" active={up !== null || down !== null} toBoard={down !== null && up === null} />
      <g transform="translate(50,67)"><Esp32Board busy={online} /></g>
      <g transform="translate(300,71)"><Sim7080 state={online ? "REGISTERED" : "off"} /></g>
      <g transform="translate(640,87)"><ServerUnit w={120} h={46} active={broker} tint="var(--user)" /></g>
      <g transform="translate(878,66)"><PhoneIcon on={broker} /></g>
      {up !== null && <g key={`u${up}`}><Bytes from={[200, 110]} to={[300, 110]} /><RadioWaves x={424} y={84} /><RadioWaves x={632} y={110} incoming /></g>}
      {down !== null && <g key={`d${down}`}><Bytes from={[300, 110]} to={[200, 110]} /><RadioWaves x={632} y={110} /><RadioWaves x={424} y={84} incoming /></g>}
      <text className="cap" x="125" y="188">ESP32</text><text className="cap s" x="125" y="208">lee sensores</text>
      <text className="cap s" x="250" y="96">UART</text>
      <text className="cap" x="360" y="188">Módulo NB-IoT</text><text className="cap s" x="360" y="208">SIM7080G (UE)</text>
      <text className="cap s" x="530" y="96">red celular y núcleo</text>
      <text className="cap" x="700" y="188">Mosquitto</text><text className="cap s" x="700" y="208">broker MQTT</text>
      <text className="cap" x="901" y="188">Panel</text>
    </svg>
  );
}

export default function Enlace() {
  const devices = useStore((s) => s.devices);
  // primero el hardware, al final el Laboratorio
  const rank = (id: string) => ({ físico: 0, simulado: 1, laboratorio: 2 }[kindOf(id, devices[id])]!) - (devices[id].online ? 0.5 : 0);
  const ids = Object.keys(devices).sort((a, b) => rank(a) - rank(b));
  const [chosen, setChosen] = useState("");
  const cur = ids.includes(chosen) ? chosen : ids[0] || "";
  const d: Dev | undefined = devices[cur];
  const kind = d ? kindOf(cur, d) : "";
  const [interval, setIntervalS] = useState(60);
  const [sent, setSent] = useState(0);
  const [mq, setMq] = useState<{ connected: boolean; broker: string } | null>(null);
  const [ue, setUe] = useState<{ imsi: string; stage: string; ip: string | null; ts: number } | null>(null);
  const [, tick] = useState(0);

  useEffect(() => {
    const load = () => {
      tick((x) => x + 1);
      api("/api/mqtt").then(setMq).catch(() => setMq(null));
      // último paso de registro de una SIM que no sea de simulación
      api("/api/subscribers/activity").then((r) => {
        const evs = r.events.filter((e: any) => !SIMULATED.includes(e.imsi));
        const last = evs[evs.length - 1];
        setUe(last ? { ...last, ip: [...evs].reverse().find((e: any) => e.imsi === last.imsi && e.ip)?.ip ?? null } : null);
      }).catch(() => {});
    };
    load(); const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, []);

  const send = async (body: any, what: string) => {
    if (!cur) return toast("No hay dispositivo conectado", "bad");
    try { await api(`/api/devices/${cur}/cmd`, { method: "POST", body: JSON.stringify(body) }); setSent(Date.now()); toast(`Orden enviada: ${what}`); } catch (e) { fail(e); }
  };

  const online = !!d?.online, ago = d?.seen ? Math.round(Date.now() / 1000 - d.seen) : null;
  const ueOk = !!ue && ["sesion", "ip", "listo"].includes(ue.stage);
  const last: Record<string, any> = d?.last || {};
  const keys = Object.keys(last).filter((k) => k !== "ts" && k !== "sim");
  const hist = d?.history || [];

  return (
    <section id="enlace">
      <div className="page-h">
        <div><h1>Enlace IoT</h1><p>La conexión de tu módulo con la red y con el broker MQTT, y todo lo que está enviando.</p></div>
        {ids.length > 0 && <label>Dispositivo <select value={cur} onChange={(e) => setChosen(e.target.value)}>{ids.map((i) => <option key={i} value={i}>{i} ({kindOf(i, devices[i])})</option>)}</select></label>}
      </div>

      <div className="card link-stage">
        <Scene d={d} online={online} broker={!!mq?.connected} sent={sent} />
        <div className="link-states">
          <div className={`link-state ${ueOk ? "ok" : ue?.stage === "rechazo" ? "bad" : ""}`}><i />
            <div><b>{ueOk ? "UE registrado en la red" : ue?.stage === "rechazo" ? "UE rechazado" : ue?.stage === "baja" ? "UE dado de baja" : "UE sin registro"}</b>
              <span>{ue ? `${ue.imsi}${ue.ip ? `, IP ${ue.ip}` : ""}, ${new Date(ue.ts * 1000).toLocaleString()}` : "El núcleo aún no vio ninguna SIM real"}</span></div></div>
          <div className={`link-state ${mq?.connected ? "ok" : "bad"}`}><i />
            <div><b>{mq?.connected ? "Broker MQTT conectado" : "Broker MQTT sin conexión"}</b><span>{mq?.broker || "sin respuesta del panel"}</span></div></div>
          <div className={`link-state ${online ? "ok" : ""}`}><i />
            <div><b>{!d ? "Ningún dispositivo ha publicado" : online ? `${cur} en línea (${kind})` : `${cur} fuera de línea (${kind})`}</b>
              <span>{ago === null ? "Esperando nb/<id>/telemetry" : `último dato hace ${fmtDur(ago)}`}</span></div></div>
        </div>
      </div>

      <Card title="Telemetría" sub={d ? `Todos los campos que publica ${cur}` : undefined}>
        {!keys.length ? <p className="muted">Cuando el ESP32 publique en <code>nb/&lt;id&gt;/telemetry</code> verás aquí cada dato. Para probar sin hardware: <code>docker compose exec app python fake_device.py esp32-sim</code></p> : (
          <div className="metrics">
            {keys.map((k) => {
              const [name, unit] = NAMES[k] || [k, ""];
              const series = hist.map((h) => h[k]).filter((v) => typeof v === "number");
              return <div key={k} className="metric"><span>{name}</span><b>{show(last[k])}{typeof last[k] === "number" && unit ? ` ${unit}` : ""}</b>{typeof last[k] === "number" && <Spark values={series} />}</div>;
            })}
          </div>
        )}
      </Card>

      <div className="grid2">
        <Card title="Mensajes recibidos">
          {!hist.length ? <p className="muted">Sin mensajes todavía.</p> : (
            <ul className="mq-feed">{hist.slice(-30).reverse().map((h, i) => {
              const { ts, ...body } = h;
              return <li key={`${ts}${i}`}>{new Date(ts * 1000).toLocaleTimeString()} <b>nb/{cur}/telemetry</b> {JSON.stringify(body)}</li>;
            })}</ul>
          )}
        </Card>
        <Card title="Órdenes al ESP32">
          <div className="switch-row"><b>LED {last.led === undefined ? "(sin dato)" : last.led ? "encendido" : "apagado"}</b>
            <button className="btn" disabled={!d} onClick={() => send({ led: !last.led }, `LED ${!last.led ? "encender" : "apagar"}`)}>{last.led ? "Apagar LED" : "Encender LED"}</button></div>
          <label className="lbl">Intervalo de envío <b>{fmtDur(interval)}</b></label>
          <input type="range" min={5} max={3600} step={5} value={interval} onChange={(e) => setIntervalS(+e.target.value)} />
          <button className="btn secondary" disabled={!d} onClick={() => send({ interval_s: interval }, "nuevo intervalo")}>Aplicar intervalo</button>
          <p className="muted small">La orden viaja por <code>nb/&lt;id&gt;/cmd</code>. Con PSM el módulo la recibe al despertar.</p>
        </Card>
      </div>
    </section>
  );
}
