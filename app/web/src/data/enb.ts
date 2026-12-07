// eNB (OAI): pila de protocolos, fichas, recorridos y arranque.
export const ENB_NODES: any[] = [
  { id: "mme", label: "MME", sub: "10.44.0.10", x: 0, y: 14, w: 110, h: 46, icon: "ctrl", ext: true },
  { id: "s1ap", label: "S1AP / SCTP", sub: "puerto 36412", x: 150, y: 14, w: 150, h: 46, icon: "doc" },
  { id: "gtpu", label: "GTP-U / UDP", sub: "puerto 2152", x: 320, y: 14, w: 150, h: 46, icon: "layers" },
  { id: "sgwu", label: "SGW-U", sub: "10.44.0.13", x: 510, y: 14, w: 110, h: 46, icon: "layers", ext: true },
  { id: "rrc", label: "RRC", sub: "conexión y SIB-NB", x: 150, y: 94, w: 150, h: 46, icon: "ctrl" },
  { id: "pdcp", label: "PDCP", sub: "cabeceras y seguridad", x: 320, y: 94, w: 150, h: 46, icon: "layers" },
  { id: "rlc", label: "RLC", sub: "segmentación y reenvío", x: 150, y: 174, w: 320, h: 46, icon: "layers" },
  { id: "mac", label: "MAC", sub: "planificación de recursos", x: 150, y: 254, w: 320, h: 46, icon: "layers" },
  { id: "phy", label: "PHY NB-IoT", sub: "NPSS·NSSS·NPBCH·NPDCCH·NPDSCH·NPUSCH·NPRACH", x: 150, y: 334, w: 320, h: 50, icon: "pulse" },
  { id: "uhd", label: "UHD → USRP", sub: "muestras IQ", x: 150, y: 414, w: 320, h: 46, icon: "chip" },
  { id: "rf", label: "Cable + atenuador", sub: "o antena autorizada", x: 150, y: 494, w: 150, h: 46, icon: "tower" },
  { id: "ue", label: "Módulo NB-IoT", sub: "UE", x: 320, y: 494, w: 150, h: 46, icon: "ue", ext: true },
];
export const ENB_EDGES: any[] = [
  { a: "mme", b: "s1ap", kind: "ctrl", label: "S1-MME" }, { a: "sgwu", b: "gtpu", kind: "user", label: "S1-U" },
  { a: "s1ap", b: "rrc", kind: "ctrl" }, { a: "gtpu", b: "pdcp", kind: "user" }, { a: "rrc", b: "pdcp", kind: "ctrl" },
  { a: "rrc", b: "rlc", kind: "ctrl" }, { a: "pdcp", b: "rlc", kind: "user" }, { a: "rlc", b: "mac", kind: "user" },
  { a: "mac", b: "phy", kind: "user" }, { a: "phy", b: "uhd", kind: "user" }, { a: "uhd", b: "rf", kind: "radio" }, { a: "rf", b: "ue", kind: "radio", label: "Uu" },
];
export const ENB_INFO: Record<string, any> = {
  mme: { t: "MME (núcleo)", d: "Con quien el eNB abre el enlace de señalización. Al arrancar, el eNB envía S1 Setup y el MME lo acepta o lo rechaza según PLMN y TAC.", cfg: [["Dirección", "10.44.0.10 (mme_ip_address de la plantilla)"], ["PLMN / TAC", "001/01 · TAC 1 (deben coincidir en ambos)"]] },
  sgwu: { t: "SGW-U (núcleo)", d: "Extremo del túnel de datos. El eNB y el SGW-U intercambian paquetes de usuario encapsulados en GTP-U.", cfg: [["Dirección", "10.44.0.13"]] },
  s1ap: { t: "S1AP sobre SCTP", d: "Protocolo de señalización entre eNB y MME: S1 Setup, Initial UE Message, Initial Context Setup, paging… Es lo primero que se verifica sin radio (S1_ONLY=1).", cfg: [["Transporte", "SCTP, puerto 36412"], ["IP del eNB", "10.44.0.40 (ENB_IPV4_ADDRESS_FOR_S1_MME)"], ["Interfaz", "eth0 del contenedor"]] },
  gtpu: { t: "GTP-U sobre UDP", d: "Túnel de datos de usuario hacia el SGW-U. Cada paquete IP del módulo viaja encapsulado con un identificador de túnel (TEID).", cfg: [["Transporte", "UDP, puerto 2152"], ["IP del eNB", "10.44.0.40 (ENB_IPV4_ADDRESS_FOR_S1U)"]] },
  rrc: { t: "RRC · control de recursos de radio", d: "Gestiona la conexión con el módulo: difunde la información del sistema (SIB-NB), establece y reconfigura la conexión y transporta los mensajes NAS que van al MME.", cfg: [["Origen", "rama develop-nb-iot de OpenAirInterface"], ["PLMN / TAC", "001/01 · tracking_area_code 1"]] },
  pdcp: { t: "PDCP", d: "Comprime/gestiona cabeceras, numera paquetes y aplica cifrado e integridad de la radio entre el módulo y el eNB.", cfg: [["Portadoras", "SRB (señalización) y DRB (datos)"]] },
  rlc: { t: "RLC", d: "Segmenta los paquetes para que quepan en los bloques de radio y, en modo con acuse, retransmite lo que se pierde.", cfg: [["Modos", "AM (con acuse) para señalización y datos"]] },
  mac: { t: "MAC · planificador", d: "Decide quién transmite cuándo: reparte los recursos de bajada (NPDCCH/NPDSCH) y subida (NPUSCH) y atiende el acceso aleatorio del módulo (NPRACH).", cfg: [["Nota", "NB-IoT usa una portadora de 180 kHz y repeticiones para ganar alcance"]] },
  phy: { t: "PHY NB-IoT", d: "Genera la señal de radio. En bajada difunde sincronismo (NPSS/NSSS) y sistema (NPBCH) y envía datos por NPDCCH/NPDSCH; en subida recibe NPRACH y NPUSCH.", cfg: [["Banda y frecuencia", "del plan RF (rf-plan.yaml)"], ["Ganancia", "tx_gain del plan, pasado tal cual a UHD como ganancia (dB); medir la potencia real con analizador"], ["Riesgo conocido", "funciones de subida no conformes con 3GPP en esta rama; probada con Quectel BC95, no con Open5GS"]] },
  uhd: { t: "UHD → USRP", d: "El driver UHD entrega al USRP las muestras IQ de la señal y recibe las del receptor. El USRP las convierte a RF con sus DAC/ADC y su oscilador.", cfg: [["Imagen", "UHD 3.15 compilado en el contenedor"], ["USB", "si el USRP es USB hay que pasar /dev/bus/usb al contenedor (compose.yaml)"], ["Sin USRP", "el eNB termina con «No USRP Device Found»"]] },
  rf: { t: "Camino de RF", d: "De la salida del USRP al módulo: por defecto cable coaxial con atenuador (≥ 60 dB); la antena solo con permiso escrito.", cfg: [["Modo", "cable + atenuación (plan RF)"], ["Regla", "se emite solo con plan válido, duración limitada y botón mantenido"]] },
  ue: { t: "Módulo NB-IoT", d: "Recibe NPSS/NSSS, lee el NPBCH, ejecuta el acceso aleatorio y desde ahí comienza el procedimiento de attach.", cfg: [["Banda", "debe coincidir con la del plan RF"]] },
};
export const LAYERS_DL = (core: boolean): any[] => [
  { title: core ? "Llega el paquete por el túnel S1-U" : "Llega la señalización del MME", hops: [[core ? "sgwu" : "mme", core ? "gtpu" : "s1ap"]], proto: core ? "GTP-U · UDP 2152" : "S1AP · SCTP 36412", msg: core ? "T-PDU" : "Downlink NAS Transport", desc: core ? "El eNB recibe un paquete IP del módulo destino dentro de un túnel GTP-U y lo desencapsula." : "El MME manda al eNB un mensaje NAS (por ejemplo, Authentication Request) dentro de S1AP.", tech: core ? "El TEID identifica a qué portadora de qué módulo pertenece." : "El eNB no interpreta el NAS: solo lo reenvía al módulo." },
  { title: core ? "Se asigna a su portadora de datos" : "RRC lo encapsula", hops: [[core ? "gtpu" : "s1ap", core ? "pdcp" : "rrc"]], proto: core ? "PDCP · DRB" : "RRC · SRB1", msg: core ? "SDU de datos" : "DLInformationTransfer-NB", desc: core ? "El paquete entra a PDCP, que le añade número de secuencia y lo cifra." : "RRC mete el mensaje NAS dentro de un mensaje RRC para el módulo.", tech: core ? "NB-IoT usa pocas portadoras de datos por módulo." : "Se envía por la portadora de señalización SRB1." },
  ...(core ? [] : [{ title: "PDCP protege el mensaje", hops: [["rrc", "pdcp"]], proto: "PDCP · SRB", msg: "PDU PDCP", desc: "Se numera, se protege su integridad y se cifra.", tech: "Con las claves derivadas en la seguridad de acceso (AS)." }]),
  { title: "RLC lo segmenta", hops: [["pdcp", "rlc"]], proto: "RLC · AM", msg: "PDU RLC", desc: "El paquete se corta en trozos que caben en un bloque de transporte NB-IoT.", tech: "En modo con acuse el módulo confirma lo recibido y el eNB retransmite si falta algo." },
  { title: "MAC lo programa", hops: [["rlc", "mac"]], proto: "MAC", msg: "Transport Block", desc: "El planificador reserva subtramas de bajada y programa la transmisión.", tech: "En NB-IoT se aplican repeticiones para llegar a módulos con mala cobertura." },
  { title: "PHY genera la señal NB-IoT", hops: [["mac", "phy"]], proto: "PHY", msg: "NPDCCH + NPDSCH", desc: "Codificación, modulación y mapeo a la portadora de 180 kHz.", tech: "Se multiplexa con NPSS/NSSS/NPBCH que se difunden siempre." },
  { title: "UHD entrega muestras IQ al USRP", hops: [["phy", "uhd"]], proto: "UHD · USB/Ethernet", msg: "Muestras IQ", desc: "El driver transfiere la señal digital al USRP.", tech: "La ganancia de transmisión del plan se traduce en el parámetro tx_gain de OAI." },
  { title: "El USRP la convierte a RF", hops: [["uhd", "rf"]], proto: "RF", msg: "Portadora de la banda del plan", desc: "El USRP emite en la frecuencia de bajada del plan RF hacia el cable y el atenuador.", tech: "Esta es la parte regulada: solo con plan válido y autorización." },
  { title: "El módulo recibe", hops: [["rf", "ue"]], proto: "Uu", msg: "Señal NB-IoT", desc: "El módulo, con su sensibilidad muy alta, decodifica el mensaje.", tech: "Con el atenuador del plan la señal llega muy debilitada al módulo." },
];
export const LAYERS_UL: any[] = [
  { title: "El módulo transmite", hops: [["ue", "rf"]], proto: "Uu · NPUSCH / NPRACH", msg: "Datos o preámbulo", desc: "El módulo emite en la frecuencia de subida. Para entrar a la red empieza con NPRACH; luego usa NPUSCH.", tech: "Subida y bajada están separadas en frecuencia (FDD)." },
  { title: "El USRP digitaliza", hops: [["rf", "uhd"]], proto: "RF → IQ", msg: "Muestras IQ", desc: "El receptor del USRP convierte la señal en muestras digitales para el PC.", tech: "rx_gain de la plantilla fija la ganancia de recepción." },
  { title: "PHY decodifica", hops: [["uhd", "phy"]], proto: "PHY", msg: "NPUSCH decodificado", desc: "Sincroniza, demodula y corrige errores para recuperar el bloque de transporte.", tech: "Aquí la rama develop-nb-iot tiene funciones de subida no conformes con 3GPP (riesgo documentado)." },
  { title: "MAC entrega el bloque", hops: [["phy", "mac"]], proto: "MAC", msg: "Transport Block", desc: "Identifica al módulo y pasa los datos a la capa superior.", tech: "También atiende el acceso aleatorio y los avances de temporización." },
  { title: "RLC reensambla", hops: [["mac", "rlc"]], proto: "RLC · AM", msg: "SDU", desc: "Junta los trozos y confirma la recepción al módulo.", tech: "" },
  { title: "PDCP descifra", hops: [["rlc", "pdcp"]], proto: "PDCP", msg: "SDU PDCP", desc: "Verifica integridad, descifra y entrega el paquete.", tech: "" },
  { title: "Sale al núcleo por S1-U", hops: [["pdcp", "gtpu"], ["gtpu", "sgwu"]], proto: "GTP-U · UDP 2152", msg: "T-PDU", desc: "El paquete IP del módulo se encapsula en GTP-U y se envía al SGW-U.", tech: "A partir de aquí lo ve el módulo «Núcleo»." },
];
export const START: any[] = [
  { k: "plan", t: "El panel valida el plan RF", d: "scripts/rf-check.sh exige banda soportada, autorización, ganancia ≤ 30, ≥ 60 dB en cable, duración 1–600 s y portadora libre." },
  { k: "up", t: "Se enciende el contenedor nb-enb-nbiot", d: "El panel arranca el contenedor ya creado (docker start)." },
  { k: "conf", t: "oai-enb-start.sh genera la configuración", d: "Rellena la plantilla enb.nbiot.conf.tmpl con banda, frecuencia, ganancia TX (tal cual el plan) y la IP del MME." },
  { k: "usrp", t: "lte-softmodem abre el USRP por UHD", d: "Sin USRP termina aquí con «No USRP Device Found»." },
  { k: "s1", t: "S1 Setup con el MME", d: "El eNB se presenta (PLMN, TAC) y el MME responde «eNB-S1 accepted».", live: "s1" },
  { k: "bcast", t: "La PHY difunde NPSS, NSSS y NPBCH", d: "El módulo ya puede sincronizarse y leer la información del sistema (SIB-NB)." },
  { k: "cut", t: "El panel corta la emisión al cumplirse la duración", d: "También se corta al detener a mano o al reiniciar el panel (RF apagada por defecto)." },
];
