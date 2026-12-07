// Mapa de la red (Resumen).
export const NODES: any[] = [
  { id: "dev", label: "ESP32", sub: "módulo NB-IoT (UE)", x: 10, y: 177, ct: null, info: "El dispositivo: un ESP32 que controla el módulo NB-IoT (SIM7080G/BG96) por comandos AT. Lee un sensor, envía los datos por radio y obedece órdenes (LED, intervalo).", links: ["Uu (radio) con el eNB", "MQTT hasta el broker, a través de la red"] },
  { id: "enb", label: "eNB NB-IoT", sub: "OAI + USRP", x: 190, y: 177, ct: ["nb-enb-nbiot", "nb-enb"], ip: "10.44.0.40", info: "La estación base. En modo real es OpenAirInterface con un USRP que emite la portadora NB-IoT; en el modo simulado es srsRAN con radio virtual. Convierte la radio en tráfico IP hacia el núcleo.", links: ["S1-MME (SCTP 36412) hacia el MME", "S1-U (GTP-U 2152) hacia el SGW-U"] },
  { id: "mme", label: "MME", sub: "registro y paging", x: 390, y: 40, ct: ["nb-mme"], ip: "10.44.0.10", info: "Recepcionista de la red: acepta al eNB (S1 Setup), autentica al módulo, aplica PLMN/TAC y gestiona el attach.", links: ["S1-MME con el eNB", "S6a (Diameter) con el HSS", "S11 (GTP-C) con el SGW-C"] },
  { id: "hss", label: "HSS", sub: "IMSI, Ki, OPc", x: 580, y: 40, ct: ["nb-hss"], ip: "10.44.0.11", info: "Libreta de suscriptores: guarda IMSI y claves y entrega los vectores de autenticación al MME.", links: ["S6a con el MME", "Lee suscriptores de MongoDB"] },
  { id: "mongo", label: "MongoDB", sub: "suscriptores", x: 770, y: 40, ct: ["nb-mongo"], ip: "10.44.0.2", info: "Base de datos donde viven los suscriptores. La WebUI y el provisionador escriben aquí; el HSS lee.", links: ["HSS (lectura)", "WebUI (alta de SIM)"] },
  { id: "sgwc", label: "SGW-C", sub: "plano de control", x: 390, y: 130, ct: ["nb-sgwc"], ip: "10.44.0.12", info: "Control del túnel de datos: crea la sesión pedida por el MME y ordena al SGW-U.", links: ["S11 con el MME", "S5-C con el PGW-C", "PFCP con el SGW-U"] },
  { id: "pgwc", label: "PGW-C / SMF", sub: "sesión e IP", x: 580, y: 130, ct: ["nb-pgwc"], ip: "10.44.0.14", info: "Crea la sesión de datos (APN internet), asigna la IP al módulo (10.58.0.0/16) y consulta al PCRF.", links: ["S5-C con el SGW-C", "Gx con el PCRF", "PFCP con el PGW-U"] },
  { id: "pcrf", label: "PCRF", sub: "políticas", x: 770, y: 130, ct: ["nb-pcrf"], ip: "10.44.0.16", info: "Reglas de calidad y cobro por sesión. Aquí solo da políticas por defecto.", links: ["Gx con el PGW-C"] },
  { id: "sgwu", label: "SGW-U", sub: "datos (túnel S1-U)", x: 390, y: 224, ct: ["nb-sgwu"], ip: "10.44.0.13", info: "Reenvía los paquetes de usuario entre el eNB (GTP-U) y el PGW-U.", links: ["S1-U con el eNB", "S5-U con el PGW-U"] },
  { id: "pgwu", label: "PGW-U / UPF", sub: "salida SGi", x: 580, y: 224, ct: ["nb-pgwu"], ip: "10.44.0.15", info: "Saca el tráfico del túnel hacia la red de datos: aquí nacen las IP 10.58.x.x y se enruta hacia el broker MQTT.", links: ["S5-U con el SGW-U", "SGi hacia la red de datos"] },
  { id: "mosq", label: "Mosquitto", sub: "broker MQTT", x: 770, y: 224, ct: ["nb-mosquitto"], ip: "10.44.0.5", info: "Broker MQTT. El ESP32 publica en nb/<id>/telemetry y escucha en nb/<id>/cmd.", links: ["SGi desde el PGW-U", "Panel (suscriptor/publicador)"] },
  { id: "app", label: "Panel", sub: "esta interfaz", x: 770, y: 318, ct: ["nb-app"], ip: "10.44.0.6", info: "Este panel: lee MQTT, ordena al eNB encenderse (con las reglas RF), gestiona los suscriptores en MongoDB y consulta Docker.", links: ["MQTT con Mosquitto", "Docker (arranca/para el eNB)", "MongoDB (alta, edición y baja de suscriptores)"] },
  { id: "webui", label: "WebUI", sub: "respaldo · Open5GS", x: 390, y: 318, ct: ["nb-webui"], ip: "10.44.0.4", info: "Interfaz oficial de Open5GS para registrar suscriptores (IMSI, Ki, OPc). Queda como respaldo: el módulo Suscriptores de este panel escribe en la misma base de datos.", links: ["MongoDB"] },
];
export const EDGES: any[] = [
  ["dev", "enb", "radio", "Uu (radio)"], ["enb", "mme", "ctrl", "S1-MME"], ["enb", "sgwu", "user", "S1-U"],
  ["mme", "hss", "ctrl", "S6a"], ["hss", "mongo", "ctrl", "datos"], ["mme", "sgwc", "ctrl", "S11"],
  ["sgwc", "pgwc", "ctrl", "S5-C"], ["pgwc", "pcrf", "ctrl", "Gx"], ["sgwc", "sgwu", "ctrl", "PFCP"],
  ["pgwc", "pgwu", "ctrl", "PFCP"], ["sgwu", "pgwu", "user", "S5-U"], ["pgwu", "mosq", "user", "SGi"],
  ["mosq", "app", "user", "MQTT"],
];
export const EDGE_OBJS = EDGES.map(([a, b, kind, label]) => ({ a, b, kind, label }));
export const ICON_OF: Record<string, any> = { dev: "ue", enb: "tower", mme: "ctrl", hss: "key", mongo: "db", sgwc: "route", pgwc: "route", pcrf: "shield", sgwu: "layers", pgwu: "layers", mosq: "cloud", app: "panel", webui: "doc" };
export const nodeBy: Record<string, any> = Object.fromEntries(NODES.map((n) => [n.id, n]));
