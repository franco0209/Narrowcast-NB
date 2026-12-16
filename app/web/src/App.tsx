import { useEffect, useState, type ReactNode } from "react";
import { Toasts } from "./components/ui";
import { coreCounts, startRealtime, useStore } from "./store";
import Resumen from "./tabs/Resumen";
import Suscriptores from "./tabs/Suscriptores";
import Nucleo from "./tabs/Nucleo";
import Enb from "./tabs/Enb";
import Radio from "./tabs/Radio";
import Enlace from "./tabs/Enlace";
import Lab from "./tabs/Lab";
import Ayuda from "./tabs/Ayuda";

const ICON: Record<string, ReactNode> = {
  resumen: <><circle cx="12" cy="5" r="2.5" /><circle cx="5" cy="18" r="2.5" /><circle cx="19" cy="18" r="2.5" /><path d="M11 7.5 6 15.7M13 7.5l5 8.2M7.5 18h9" /></>,
  suscriptores: <><path d="M6 3h8l4 4v14H6z" /><rect x="9" y="11" width="6" height="6" rx="1" /></>,
  nucleo: <><rect x="4" y="4" width="16" height="6" rx="1.5" /><rect x="4" y="14" width="16" height="6" rx="1.5" /><path d="M8 7h.01M8 17h.01" /></>,
  enb: <><path d="m8 21 4-11 4 11M9.5 17h5" /><path d="M8 6.5a5 5 0 0 0 0 6M16 6.5a5 5 0 0 1 0 6M5 4a9 9 0 0 0 0 11M19 4a9 9 0 0 1 0 11" /></>,
  radio: <><path d="M12 3v8" /><path d="M7 6a8 8 0 1 0 10 0" /></>,
  enlace: <><rect x="3" y="8" width="9" height="9" rx="1.5" /><path d="M6 8V5M9 8V5M6 20v-3M9 20v-3M15 9a5 5 0 0 1 0 7M18 6a9 9 0 0 1 0 13" /></>,
  lab: <path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M7.5 15h9" />,
  guia: <><circle cx="12" cy="12" r="9" /><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7M12 17h.01" /></>,
};

type Tab = [string, string, () => JSX.Element];
// El orden del primer grupo es el de la cadena real: SIM → núcleo → estación base → radio → dispositivo.
const GROUPS: [string, Tab[]][] = [
  ["Red real", [["resumen", "Resumen", Resumen], ["suscriptores", "Suscriptores", Suscriptores], ["nucleo", "Núcleo", Nucleo],
    ["enb", "eNB (OAI)", Enb], ["radio", "Radio", Radio], ["enlace", "Enlace IoT", Enlace]]],
  ["Aprender", [["lab", "Laboratorio", Lab], ["guia", "Ayuda", Ayuda]]],
];
const TABS = GROUPS.flatMap((g) => g[1]);
const fromHash = () => {
  let h = location.hash.slice(1).split("/")[0];
  if (h === "dispositivo") h = "enlace"; // enlaces antiguos
  return TABS.some((t) => t[0] === h) ? h : "resumen";
};

function Clock() {
  const [t, setT] = useState(new Date().toLocaleTimeString());
  useEffect(() => { const i = setInterval(() => setT(new Date().toLocaleTimeString()), 1000); return () => clearInterval(i); }, []);
  return <span className="side-clock">{t}</span>;
}

export default function App() {
  const [tab, setTab] = useState(fromHash);
  const st = useStore((s) => s);
  useEffect(() => {
    startRealtime();
    if (location.search.includes("still")) document.documentElement.classList.add("still");
    const f = () => setTab(fromHash());
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  const open = (name: string) => { history.replaceState(null, "", "#" + name); setTab(name); window.scrollTo(0, 0); };

  const { total, run } = coreCounts(st);
  const online = Object.values(st.devices).filter((d) => d.online).length;
  // Línea de estado bajo cada entrada del menú: [texto, color]
  const state: Record<string, [string, string]> = {
    nucleo: total ? [`${run} de ${total} servicios`, run >= total ? "ok" : "bad"] : ["sin datos", ""],
    suscriptores: [`${st.core.subscribers.length} SIM dadas de alta`, ""],
    radio: st.radio.running ? ["EMITIENDO", "hot"] : st.radio.unknown ? ["sin conexión", "bad"] : st.radio.preparing ? ["sesión en curso", "hot"] : ["apagada", ""],
    enlace: online ? [`${online} en línea`, "ok"] : ["sin dispositivos", ""],
  };
  const View = TABS.find((t) => t[0] === tab)![2];
  return (
    <div className={`shell${tab === "lab" ? " rail" : ""}`}>
      <div className="bg-glow" aria-hidden="true" />
      <aside className="side">
        <div className="side-brand">
          <svg viewBox="0 0 32 32" width="40" height="40" aria-hidden="true"><circle cx="16" cy="16" r="3" className="b-core" /><circle cx="16" cy="16" r="8" className="b-ring r1" /><circle cx="16" cy="16" r="13" className="b-ring r2" /></svg>
          <div><h1>Narrowcast-NB</h1><small>Red privada NB-IoT</small></div>
        </div>
        <nav aria-label="Secciones">
          {GROUPS.map(([g, items]) => (
            <div key={g} className="side-group">
              <h2>{g}</h2>
              {items.map(([id, label]) => (
                <button key={id} className={id === tab ? "active" : ""} aria-current={id === tab ? "page" : undefined} title={label} onClick={() => open(id)}>
                  <svg viewBox="0 0 24 24" aria-hidden="true">{ICON[id]}</svg>
                  <span><b>{label}</b>{state[id] && <small className={state[id][1]}>{state[id][0]}</small>}</span>
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="side-foot">
          <button className={`rf ${st.radio.running ? "hot" : ""}`} onClick={() => open("radio")}>
            <i /><span>{"RF " + state.radio[0]}</span>
          </button>
          <Clock />
        </div>
      </aside>
      <main className={tab === "lab" ? "wide-main" : "panel"}><div className="tab active" key={tab}><View /></div></main>
      <Toasts />
    </div>
  );
}
