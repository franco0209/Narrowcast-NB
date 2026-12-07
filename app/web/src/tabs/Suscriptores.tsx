import { useCallback, useEffect, useRef, useState } from "react";
import { Card } from "../components/ui";
import { api, bus, hexRand } from "../lib";
import { fail, refreshCore, toast } from "../store";

const blank = { imsi: "", k: "", opc: "", amf: "8000", sqn: "000000000000", msisdn: "", apn: "internet" };

const ORIGIN: Record<string, [string, string]> = {
  env: ["Prueba, de .env", "La carga subscriber-provisioner en cada «docker compose up», para la radio virtual. Si la borras, vuelve a aparecer."],
  lab: ["Nodo del Laboratorio", "La crea el botón «Preparar» del Laboratorio para su nodo de riego."],
  manual: ["Alta manual", "Creada en este panel, por CSV o en la WebUI de Open5GS."],
};

// Plantilla que se descarga. Las líneas con # se ignoran al importar.
const TEMPLATE = [
  "sep=,",
  "imsi,k,opc,msisdn,apn",
  "# Una SIM por linea. Obligatorios: imsi, k, opc. Opcionales: msisdn y apn (si falta, internet).",
  "# imsi: 15 digitos que empiezan por 00101",
  "# k y opc: 32 caracteres hexadecimales (0-9 y A-F). Deben ser los grabados en la SIM.",
  "# En Excel importa la columna imsi como TEXTO o se perderán los ceros iniciales.",
  "# Ejemplo (quita el # y cambia los valores):",
  "# 001010000000101,00112233445566778899AABBCCDDEEFF,FFEEDDCCBBAA99887766554433221100,,internet",
  "",
].join("\r\n");

function downloadTemplate() {
  const url = URL.createObjectURL(new Blob([TEMPLATE], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url; a.download = "suscriptores-plantilla.csv"; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------------------------------------------------------------- recorrido de la SIM
type Ev = { ts: number; imsi: string; stage: string; ip: string | null };
const STOPS: [string, string][] = [["SIM", "módulo o simulador"], ["MME", "recibe el registro"], ["HSS", "comprueba las claves"], ["Sesión", "SGW y PGW dan IP"], ["Registrada", "ya puede enviar datos"]];
// etapa del log del núcleo → parada que se ilumina
const STOP_OF: Record<string, number> = { mme: 1, rechazo: 2, sesion: 3, ip: 3, listo: 4, baja: 4 };
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const when = (ts: number) => new Date(ts * 1000).toLocaleString();

function useActivity() {
  const [history, setHistory] = useState<Ev[]>([]);
  const [lit, setLit] = useState<{ imsi: string; i: number; fail: boolean; text: string } | null>(null);
  const done = useRef(new Set<string>());
  const queue = useRef<Ev[]>([]), busy = useRef(false), alive = useRef(true);

  const play = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    let last = -1, imsi = "";
    while (queue.current.length && alive.current) {
      const e = queue.current.shift()!;
      const to = STOP_OF[e.stage] ?? 1;
      if (e.imsi !== imsi) { imsi = e.imsi; last = -1; }
      // se encienden también las paradas intermedias que no dejan línea en el log (p. ej. el HSS cuando acepta)
      for (let i = e.stage !== "baja" && to > last ? last + 1 : to; i <= to && alive.current; i++) {
        const fail = e.stage === "rechazo" && i === to;
        const text = fail ? `El HSS rechazó ${e.imsi}: no está dada de alta` : e.stage === "baja" ? `${e.imsi} se dio de baja` : e.ip && i === to ? `${e.imsi} recibió la IP ${e.ip}` : `${e.imsi}: ${STOPS[i][0]}, ${STOPS[i][1]}`;
        setLit({ imsi: e.imsi, i, fail, text });
        await sleep(800);
      }
      last = to;
    }
    await sleep(2500);
    busy.current = false;
    if (!alive.current) return;
    if (queue.current.length) play(); else setLit(null);
  }, []);

  useEffect(() => {
    alive.current = true;
    let since = 0, running = false;
    const poll = async () => {
      if (running) return;
      running = true;
      try {
        const r = await api(`/api/subscribers/activity?since=${since}`);
        // el margen de abajo puede traer dos veces el mismo evento: se descarta el repetido
        const fresh: Ev[] = r.events.filter((e: Ev) => !done.current.has(`${e.ts}${e.imsi}${e.stage}`));
        fresh.forEach((e) => done.current.add(`${e.ts}${e.imsi}${e.stage}`));
        if (fresh.length) setHistory((h) => [...h, ...fresh].slice(-200));
        if (since && fresh.length) { queue.current.push(...fresh); play(); }
        since = r.now - 1.5 > since ? r.now - 1.5 : since; // margen: el log puede llegar con retraso
      } catch { /* núcleo apagado */ }
      running = false;
    };
    const t = setInterval(poll, 1500);
    poll();
    return () => { alive.current = false; clearInterval(t); };
  }, [play]);

  /** Vuelve a iluminar el último registro de una SIM (según lo que quede en los logs). */
  const replay = (imsi: string) => {
    const mine = history.filter((e) => e.imsi === imsi);
    let from = mine.length - 1;
    while (from > 0 && mine[from].ts - mine[from - 1].ts < 20) from--;
    queue.current = mine.slice(Math.max(0, from));
    play();
  };
  return { history, lit, replay };
}

function Route({ lit }: { lit: ReturnType<typeof useActivity>["lit"] }) {
  const X = (i: number) => 20 + i * 232;
  return (
    <Card className="route-card" title="Recorrido de una SIM por la red" sub={<span className="muted">Se enciende cuando el núcleo registra actividad, real o del Laboratorio.</span>}>
      <svg className="route" viewBox="0 0 1120 130" role="img" aria-label={lit?.text || "Sin actividad"}>
        {STOPS.slice(1).map((_, i) => <path key={i} d={`M${X(i) + 168},65 H${X(i + 1) - 4}`} className={`wire-r ${lit ? (lit.i === i + 1 ? "lit" : lit.i > i + 1 ? "past" : "") : ""}`} />)}
        {STOPS.map(([t, s], i) => (
          <g key={t} className={`stop ${lit ? (lit.i === i ? (lit.fail ? "fail" : "lit") : lit.i > i ? "past" : "") : ""}`}>
            <rect x={X(i)} y={26} width={164} height={78} rx={14} />
            <text x={X(i) + 82} y={62}>{t}</text><text className="s" x={X(i) + 82} y={84}>{s}</text>
          </g>
        ))}
      </svg>
      <p className="route-note" role="status">{lit ? <b>{lit.text}</b> : <span className="muted">En espera de que alguna SIM se registre.</span>}</p>
    </Card>
  );
}

// ---------------------------------------------------------------- pestaña
export default function Suscriptores() {
  const [subs, setSubs] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [form, setForm] = useState<typeof blank | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [csvErrs, setCsvErrs] = useState<string[]>([]);
  const formRef = useRef<HTMLDivElement>(null);
  const { history, lit, replay } = useActivity();

  const load = useCallback(async () => {
    try { setSubs(await api("/api/subscribers")); setErr(""); } catch (e: any) { setErr(e.message); }
  }, []);
  useEffect(() => { load(); return bus.on("subs", load); }, [load]);

  const open = (imsi?: string) => {
    const s = imsi ? subs.find((x) => x.imsi === imsi) : null;
    setEditing(imsi || null);
    setForm({ ...blank, imsi: imsi || "", amf: s?.amf || "8000", msisdn: s?.msisdn || "", apn: s?.apn[0] || "internet" });
    setTimeout(() => formRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }));
  };
  const set = (k: string, v: string) => setForm((f) => (f ? { ...f, [k]: v } : f));
  const save = async () => {
    if (!form) return;
    const body = { imsi: form.imsi.trim(), k: form.k.trim(), opc: form.opc.trim(), amf: form.amf.trim() || "8000", sqn: form.sqn.trim() || "000000000000", msisdn: form.msisdn.trim(), apn: form.apn.trim() || "internet" };
    try {
      if (editing) await api("/api/subscribers/" + editing, { method: "PUT", body: JSON.stringify(body) });
      else await api("/api/subscribers", { method: "POST", body: JSON.stringify(body) });
      toast(editing ? "Suscriptor actualizado" : "Suscriptor creado", "ok"); setForm(null); setEditing(null); load(); refreshCore();
    } catch (e) { fail(e); }
  };
  const del = async (imsi: string) => {
    if (!confirm(`¿Borrar el suscriptor ${imsi}?\nLa SIM dejará de poder registrarse en esta red.`)) return;
    try { await api("/api/subscribers/" + imsi, { method: "DELETE" }); toast("Suscriptor borrado", "ok"); load(); refreshCore(); } catch (e) { fail(e); }
  };
  const importCsv = async (ev: React.ChangeEvent<HTMLInputElement>) => {
    const f = ev.target.files?.[0]; if (!f) return;
    const rows = (await f.text()).replace(/^\ufeff/, "").split(/\r?\n/).map((l) => l.replace(/"/g, "").trim())
      .filter((l) => l.replace(/[,;\t]/g, "") && !/^(imsi|sep=)/i.test(l) && !l.startsWith("#"));
    let ok = 0; const errs: string[] = [];
    for (const r of rows) {
      const [imsi, k, opc, msisdn, apn] = r.split(/[,;\t]/).map((x) => x.trim());
      if (!/^\d{15}$/.test(imsi)) { errs.push(`${imsi}: el IMSI no tiene 15 dígitos. Si usaste Excel, guarda esa columna como texto para no perder los ceros.`); continue; }
      try { await api("/api/subscribers", { method: "POST", body: JSON.stringify({ imsi, k, opc, msisdn: msisdn || "", apn: apn || "internet" }) }); ok++; } catch (e: any) { errs.push(`${imsi}: ${e.message}`); }
    }
    ev.target.value = ""; setCsvErrs(errs);
    toast(rows.length ? `Importadas ${ok} de ${rows.length} SIM` : "El archivo no tiene ninguna SIM", ok === rows.length && ok ? "ok" : "bad"); load(); refreshCore();
  };

  return (
    <section id="suscriptores">
      <div className="page-h">
        <div><h1>Suscriptores</h1><p>Las SIM que tu red deja entrar. Lo que guardas aquí lo lee el HSS en el siguiente intento de conexión.</p></div>
        <button className="btn" onClick={() => open()}>Nuevo suscriptor</button>
      </div>

      <Route lit={lit} />

      {err ? <Card><p className="muted">{err}</p></Card> : (
        <div className="sims">
          {subs.map((s) => {
            const used = history.filter((e) => e.imsi === s.imsi).pop();
            const [label, why] = ORIGIN[s.origin] || ORIGIN.manual;
            return (
              <article key={s.imsi} className={`sim ${lit?.imsi === s.imsi ? "live" : ""}`}>
                <div className="sim-top"><i className="sim-chip" aria-hidden="true" /><div className="sim-imsi"><span>{s.imsi.slice(0, 5)}</span>{s.imsi.slice(5)}</div></div>
                <span className={`sim-origin ${s.origin || "manual"}`}>{label}</span>
                <p>{why}</p>
                <p>APN {s.apn.join(", ")}, AMF {s.amf}{s.msisdn && `, MSISDN ${s.msisdn}`}</p>
                <p>{used ? `Último uso: ${when(used.ts)}` : "Sin uso en los registros del núcleo"}</p>
                <div className="row">
                  <button className="btn secondary sm" disabled={!used} onClick={() => replay(s.imsi)}>Repetir recorrido</button>
                  <button className="btn secondary sm" onClick={() => open(s.imsi)}>Editar</button>
                  <button className="btn secondary sm danger" onClick={() => del(s.imsi)}>Borrar</button>
                </div>
              </article>
            );
          })}
          {!subs.length && <p className="muted">Aún no hay SIM. Crea una o impórtalas con el CSV.</p>}
        </div>
      )}

      {form && (
        <div className="card" ref={formRef}>
          <div className="card-h"><h2>{editing ? `Editar ${editing}` : "Nuevo suscriptor"}</h2>
            <button className="btn secondary" onClick={() => { set("k", hexRand(16)); set("opc", hexRand(16)); toast("K y OPc aleatorios generados: cópialos ahora, grábalos en la SIM"); }}>Generar K y OPc aleatorios</button></div>
          <div className="two">
            <div><label className="lbl">IMSI (15 dígitos: 00101 + número)</label><input inputMode="numeric" placeholder="001010000000101" autoComplete="off" value={form.imsi} disabled={!!editing} onChange={(e) => set("imsi", e.target.value)} /></div>
            <div><label className="lbl">MSISDN (opcional)</label><input inputMode="numeric" autoComplete="off" value={form.msisdn} onChange={(e) => set("msisdn", e.target.value)} /></div>
          </div>
          <div className="two">
            <div><label className="lbl">K / Ki (32 hex)</label><input autoComplete="off" spellCheck={false} placeholder={editing ? "vacío = no cambiar" : "32 caracteres hexadecimales"} value={form.k} onChange={(e) => set("k", e.target.value)} /></div>
            <div><label className="lbl">OPc (32 hex)</label><input autoComplete="off" spellCheck={false} placeholder={editing ? "vacío = no cambiar" : "32 caracteres hexadecimales"} value={form.opc} onChange={(e) => set("opc", e.target.value)} /></div>
          </div>
          <div className="three">
            <div><label className="lbl">AMF (4 hex)</label><input autoComplete="off" value={form.amf} onChange={(e) => set("amf", e.target.value)} /></div>
            {editing && <div><label className="lbl">SQN (12 hex)</label><input autoComplete="off" value={form.sqn} onChange={(e) => set("sqn", e.target.value)} /></div>}
            <div><label className="lbl">APN</label><input autoComplete="off" value={form.apn} onChange={(e) => set("apn", e.target.value)} /></div>
          </div>
          <div className="row" style={{ marginTop: 14 }}><button className="btn" onClick={save}>Guardar</button><button className="btn secondary" onClick={() => { setForm(null); setEditing(null); }}>Cancelar</button></div>
        </div>
      )}

      <Card title="Cargar varias SIM con un CSV">
        <div className="csv-box">
          <ol>
            <li>Descarga la plantilla. Trae las columnas y las instrucciones dentro.</li>
            <li>Escribe una SIM por línea: <code>imsi,k,opc,msisdn,apn</code>.</li>
            <li>Guarda el archivo como CSV y súbelo. Las SIM que ya existan no se modifican.</li>
          </ol>
          <div className="csv-acts">
            <button className="btn" onClick={downloadTemplate}>Descargar plantilla CSV</button>
            <label className="btn secondary" htmlFor="sub-csv">Subir CSV completado</label>
            <input type="file" id="sub-csv" accept=".csv,.txt" hidden onChange={importCsv} />
          </div>
        </div>
        {csvErrs.length > 0 && <div className="drop-err" role="alert">{csvErrs.map((e) => <div key={e}>{e}</div>)}</div>}
      </Card>

      <Card title="Qué es cada dato">
        <div className="grid2 inner">
          <div><b>IMSI</b><p className="muted small">Identidad de la SIM. Empieza por el PLMN de la red (001 01).</p></div>
          <div><b>K y OPc</b><p className="muted small">Claves secretas compartidas entre la SIM y el HSS. Deben ser idénticas a las grabadas en la SIM. El panel nunca las muestra.</p></div>
          <div><b>AMF y SQN</b><p className="muted small">AMF suele ser 8000. SQN es un contador que el HSS avanza solo.</p></div>
          <div><b>APN</b><p className="muted small">Red de datos. «internet» da una IP de 10.58.0.0/16 y debe coincidir con la del módulo.</p></div>
        </div>
      </Card>
    </section>
  );
}
