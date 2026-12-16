import { useEffect, useState } from "react";
import { Card, Pill, Seg } from "../components/ui";
import { api } from "../lib";
import { fail, setState, useStore } from "../store";
import "../styles/campo.css";

const tasks: Record<string,string> = {core_udp:"Aplicando MME CP2",host:"Ajustando Linux", core:"Preparando Open5GS", modem:"Configurando el módem", scan:"Escuchando el canal", session:"Sesión en curso", off:"Apagando el módem"};
const date = (id:string) => id.replace(/(....)(..)(..)-(..)(..)(..)/, "$3/$2/$1 · $4:$5:$6");

function History({job}:{job:string}) {
  const [rows,setRows] = useState<any[]>([]);
  const [all,setAll] = useState(false);
  useEffect(() => { api("/api/campo/history").then(setRows).catch(fail); },[job]);
  const successes = rows.filter(r=>r.modem && r.mme).length;
  return <Card title="Sesiones de campo" sub={`${successes} con registro confirmado · ${rows.length} con diagnóstico`}>
    <p className="muted small">El registro requiere CEREG 1 o 5 y Attach complete en la misma sesión. La transferencia de datos se verifica por separado.</p>
    {(all ? rows : rows.slice(0,5)).map(r=><details key={r.id} className="fx-history">
      <summary><span>{date(r.id)}</span><b className={r.modem && r.mme ? "fx-ok" : ""}>{r.udp?.delivered ? "UDP recibido · 20 bytes" : r.udp && r.modem && r.mme ? "Registro sin entrega UDP" : r.modem && r.mme ? "Registrado" : r.status}</b><span>{r.seconds == null ? "—" : r.seconds+" s"}</span></summary>
      <div className="fx-detail">
        <b>Módem · {r.modem ? "CEREG registrado" : "sin confirmar"}　 MME · {r.mme ? "Attach complete" : "sin confirmar"}</b>
        {r.modem && <p>Primer registro observado · {r.first == null ? "sin marca de tiempo" : r.first+" s"}　 IP del módem · {r.ip || "sin dato"}</p>}
        {r.udp && <p>UDP · Módem {r.udp.local?"aceptó":"sin confirmación"} · MME {r.udp.forwarded?"reenvió":"sin evidencia NAS"} · PGW-U {r.udp.delivered?"confirmó el mensaje y la IP":"sin entrega verificada"}</p>}
        <p>{Object.entries(r.events || {}).map(([k,n])=>k+" × "+n).join(" · ")}</p>
        {!(r.modem && r.mme) && <p>{r.hint}</p>}
        {r.warnings.map((w:string)=><div key={w}>{w}</div>)}
      </div>
    </details>)}
    {rows.length>5 && <button className="btn secondary sm" onClick={()=>setAll(!all)}>{all?"Mostrar solo las últimas":"Ver las "+rows.length+" sesiones"}</button>}
  </Card>;
}

export default function Campo() {
  const f = useStore(s=>s.field);
  const [pending,setPending] = useState("");
  const [mode,setMode] = useState("cable");
  const [udp,setUdp] = useState(false);
  const [who,setWho] = useState("");
  const [att,setAtt] = useState("");
  const [auth,setAuth] = useState(false);
  const [confirm,setConfirm] = useState("");
  const [now,setNow] = useState(Date.now());
  useEffect(()=>{const id=setInterval(()=>setNow(Date.now()),1000);return ()=>clearInterval(id);},[]);
  const act = async (action:string) => {
    setPending(action);
    try {
      const field = await api("/api/campo/"+action, {method:"POST",headers:{"Content-Type":"application/json","X-Narrowcast":"campo"},
        body:JSON.stringify(action==="session" ? {who,mode,udp:udp && f.cp2,attenuation:Number(att),authorized:auth,confirm} : {})});
      setState({field});
      if(action==="session"){setAuth(false);setConfirm("");setUdp(false);}
    } catch(e) {fail(e);} finally {setPending("");}
  };
  const emergency = () => api("/api/radio/stop",{method:"POST"}).catch(fail);
  if(f.offline) return <Card title="Sin conexión con labs"><p>No se puede confirmar el estado del equipo. El panel volverá a conectar automáticamente.</p><button className="btn fx-stop" onClick={emergency}>Solicitar parada del eNB</button></Card>;
  const job = f.job || pending, locked = !!job || f.tx || f.lab;
  const steps:[string,string,string,boolean,string][] = [
    ["host","Equipo y tiempo real",`IRQ ${f.irq.join(", ") || "—"} → CPU ${f.cpu || "—"} · eNB en CPU 12–15 · ${f.buffers?"32 MiB":"búfer pendiente"} · ${f.perf?"performance":"revisar CPU"}`,f.host && f.hostOK,"Aplicar ajustes"],
    ["core","Núcleo Open5GS",`MME ${f.core.mme || "detenido"} · PGW-C ${f.core.pgwc || "detenido"} · PCRF ${f.core.pcrf || "detenido"}`,f.coreOK,f.cp2?"Volver a CP1":"Aplicar núcleo"],
    ["modem","Módem SIM7000G",f.usb ? (f.modem?"NB-IoT en B8 confirmado · CFUN 0":"USB disponible · falta verificar B8 y CFUN 0") : "Conecta el módulo a ttyACM0 y revisa el acceso.",f.usb && f.modem,"Preparar módem"],
    ["scan","Barrido del X300",f.scan ? `Canal libre · válido por ${f.scan} s` : "Solo recepción. Repite el barrido tras cualquier ajuste.",f.scan>0,"Hacer barrido"]
  ];
  const ready = steps.every(s=>s[3]) && f.ram>=1024;
  const allowed = ready && auth && who.trim().length>=3 && confirm==="EMITIR" && (mode==="antena" || (+att>=60 && +att<=120));
  const remaining = Math.max(0, Math.ceil(f.txStart+120-now/1000));
  return <section className="fx">
    <div className="page-h"><div><h1>Radio de campo</h1><p>USRP X300 · SIM7000G · Perfil fix21</p></div>
      <Pill kind={f.tx?"hot":""}>{f.tx?"eNB emitiendo":job==="session"?"Sesión activa":"eNB apagado"}</Pill>
    </div>
    <div className="fx-band">
      <div><small>Red privada</small><b>999 / 70</b></div><div><small>Canal NB-IoT</small><b>B8 · 3518</b></div>
      <div><small>Bajada / subida</small><b>931,8 / 886,8 MHz</b></div><div><small>Ganancia TX</small><b>0 dB</b></div><div><small>Límite de sesión</small><b>120 s</b></div>
    </div>
    {f.lab && <p className="warn-box">Detén el eNB simulado en Laboratorio antes de usar el X300.</p>}
    {(!f.net || f.ram<1024) && <p className="warn-box">{!f.net?"Sin enlace Ethernet en enp109s0.":"Se necesita 1 GiB libre en memoria compartida."}</p>}
    <div className="fx-cols">
      <Card title="Preparación" right={<Pill kind={ready?"on":""}>{steps.filter(s=>s[3]).length} de 4</Pill>}>
        {steps.map(([id,title,desc,ok,label],i)=><div className="fx-step" key={id}>
          <i className={ok?"done":""}>{ok?"✓":i+1}</i><div><b>{title}</b><small>{desc}</small></div>
          <button className="btn secondary sm" disabled={locked || (id==="modem" && !f.usb)} onClick={()=>{if(id!=="core" || window.confirm("Aplicar el perfil de campo puede reiniciar MME, PGW-C y PCRF e interrumpir las conexiones actuales. ¿Continuar?")) act(id);}}>{job===id?"En curso…":label}</button>
        </div>)}
        {!f.cp2 && <button className="btn secondary sm" disabled={locked} onClick={()=>{if(window.confirm("Se aplicará el MME CP2 para pruebas UDP y se reiniciará el MME. ¿Continuar?")) act("core_udp");}}>Habilitar prueba UDP · CP2</button>}
        <p className="muted small">Ubuntu pide autorización en el escritorio de labs para ajustar la CPU. El núcleo se aplica sobre los servicios activos.</p>
        <details><summary>Configuración de la sesión</summary><p className="small">Standalone · 25 PRB · PCI 0 · APN internet · CP-CIoT · Turbo 2 · CFO 0 · TX shift 2. Centro nominal 930/885 MHz, ajuste de −7,5 kHz. Trazas en RAM ({f.ram} MiB libres).</p></details>
      </Card>
      <Card title="Control de sesión">
        {job==="session" || f.tx ? <div className="fx-live" aria-live="polite">
          <strong>{f.stopping?"Deteniendo…":f.tx && f.txStart ? remaining+" s" : f.tx?"Emitiendo":"Preparación o cierre"}</strong>
          <p>El equipo controla la duración aunque cierres esta página.</p>
          <button className="btn fx-stop" disabled={f.stopping} onClick={()=>job==="session"?act("stop"):emergency()}>Detener ahora</button>
        </div> : <fieldset disabled={locked}>
          <Seg value={mode} options={[["cable","Cable"],["antena","Antena"]]} onChange={m=>{setMode(m);setAuth(false);setConfirm("");}}/>
          {mode==="cable" ? <label>Atenuación real (dB)<input type="number" min="60" max="120" placeholder="Mínimo 60" value={att} onChange={e=>setAtt(e.target.value)}/></label> :
          <p className="warn-box">La señal saldrá al aire. Se requiere permiso escrito vigente para estas frecuencias.</p>}
          {f.cp2 && <label className="fx-check"><input type="checkbox" checked={udp} onChange={e=>{setUdp(e.target.checked);setConfirm("");}}/>Tras el registro, enviar 20 bytes de prueba al PGW-U por UDP. Solo subida experimental.</label>}
          <label>Autorizado por<input value={who} maxLength={90} onChange={e=>setWho(e.target.value)} placeholder="Nombre del responsable"/></label>
          <label className="fx-check"><input type="checkbox" checked={auth} onChange={e=>setAuth(e.target.checked)}/>Confirmo el permiso vigente y la conexión indicada para esta sesión.</label>
          <label>Escribe EMITIR para confirmar<input autoComplete="off" value={confirm} onChange={e=>setConfirm(e.target.value)}/></label>
          <button className="btn fx-go" disabled={!allowed || locked} onClick={()=>act("session")}>{udp && f.cp2?"Iniciar sesión con prueba UDP":"Iniciar sesión de 120 s"}</button>
          <small>{ready?"Se repetirá el barrido antes de emitir.":"Completa las comprobaciones para habilitar la sesión."}</small>
        </fieldset>}
      </Card>
    </div>
    <Card title="Actividad del equipo" right={<button className="btn secondary sm" disabled={!!job || !f.usb} onClick={()=>act("off")}>Apagar radio del módem</button>}>
      <div aria-live="polite">{f.error && <p className="warn-box">{f.error}</p>}
        {job ? <b>{tasks[job] || "Deteniendo"}…</b> : !f.error && <span className="muted">{f.last?"Última operación finalizada.":"Listo para preparar el equipo."}</span>}
      </div>
      {(job==="session" || f.last==="session") && <div className="fx-metrics">{["S1","NPRACH","RAR programado","Msg3 en MAC","RRC completo","CEREG"].map(k=><Pill key={k} kind={f.metrics?.includes(k)?"on":""}>{k}</Pill>)}</div>}
      {f.log.length>0 && <pre className="fx-log">{f.log.slice(-14).join("\n")}</pre>}
    </Card>
    <History job={job}/>
  </section>;
}
