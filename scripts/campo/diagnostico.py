"""Diagnóstico pasivo. Los informes breves solo incluyen campos seleccionados."""
import argparse
import json
import re
import struct
import time
from pathlib import Path

ANSI = re.compile(r'\x1b\[[0-9;]*[a-zA-Z]')
EVENTOS = {
    "S1": r"s1ap_eNB_handle_s1_setup_response",
    "NPRACH": r"detection !!!\s+at frame \d+",
    "RAR programado": r"\[MSG2\] RARDCI \d+-",
    "RAR en PHY": r"DCIN1 RAR and packing DCI",
    "Msg3 previsto": r"MSG3 process at PHY",
    "NPUSCH OK en PHY": r"\bNPUSCH OK\b",
    "NPUSCH fallido": r"\bNPUSCH NOT OK\b",
    "Msg3 no reconocido por RRC": r"unknown MSG3 format for NB-IoT",
    "Solicitud RRC": r"The decode CCH MSG is RRC connection Request NB",
    "Msg3 en MAC": r"Receive MSG3 T-CRNTI",
    "Msg4 programado": r"\[MSG4\] UE:\w+ MSG4DCI \d+-",
    "RRC completo": r"RRCConnectionSetupComplete-NB|selectedPLMN_Identity_r13\s*:",
    "RA sin espacio": r"no free RA template",
    "PRACH ocupado": r"PRACH thread busy",
    "X300": r"\[recv\] X300",
    "aborto": r"exit_fun|Segmentation fault|Assertion .*failed|AssertFatal",
}
PATRONES = {k: re.compile(v) for k, v in EVENTOS.items()}
UHD = {1: "TIMEOUT", 2: "LATE_COMMAND", 4: "BROKEN_CHAIN",
       8: "OVERFLOW", 12: "ALIGNMENT", 15: "BAD_PACKET"}
RX = re.compile(r"\[recv\] X300 (UHD RX error|RX retry deadline|timestamp discontinuity|"
                r"missing timestamp|invalid RX length|invalid RX configuration): "
                r"(-?\d+)/(\d+) samples, first=(-?\d+), last=(-?\d+), valid=([01]), code=(\d+)")
CEREG = re.compile(r"\+CEREG:\s*[0-5]\s*,\s*([0-5])\b")


def leer(d, nombre):
    p = d / nombre
    return ANSI.sub("", p.read_text(errors="replace")) if p.is_file() else ""


def red(d):
    def datos(nombre):
        return {k: int(v) for k, v in re.findall(
            r"^([a-zA-Z0-9_.-]+) (\d+)$", leer(d, nombre), re.M)
                if re.search("drop|miss|err|fifo|over|short|crc", k, re.I)}
    a, b = datos("red_antes.txt"), datos("red_despues.txt")
    comunes = sorted(a.keys() & b.keys())
    if not comunes or any(b[k] < a[k] for k in comunes):
        return None
    return {k: b[k] - a[k] for k in comunes if b[k] > a[k]}


def recepcion(e):
    m = RX.search(e)
    if m:
        motivo = m[1]
        n, total, first, last, valid, code = map(int, m.groups()[1:])
        return dict(motivo=UHD.get(code, motivo), muestras=n, pedidas=total,
                    primer_tick=first, ultimo_tick=last if valid else None, codigo=code)
    m = re.search(r"Asked for (\d+) samples, got (-?\d+) from USRP", e)
    if m:
        return dict(motivo="lectura incompleta", muestras=int(m[2]), pedidas=int(m[1]))
    m = re.search(r"got (-?\d+) of (\d+)", e)
    if m:
        return dict(motivo="lectura incompleta", muestras=int(m[1]), pedidas=int(m[2]))
    if "[recv] X300" in e:
        return dict(motivo="registro X300 incompleto")
    return None


# UHD escribe indicadores consecutivos sin salto de línea. El umbral solo
# filtra texto ordinario, no mide paquetes perdidos ni duración de la caída.
RACHA_L = re.compile(r"L{32,}")


def traza_uhd(path):
    """Formato narrowcast.trace=1, little endian. Orden de observación en host."""
    if not path.is_file():
        return None
    fila = struct.Struct("<5q4i")
    if not path.stat().st_size or path.stat().st_size % fila.size:
        return {"error": "tamaño inválido"}
    primero = {}
    anterior = None
    with path.open("rb") as f:
        while raw := f.read(fila.size):
            inicio, fin, _, _, _, _, codigo, _, tx = fila.unpack(raw)
            if not inicio:  # reserva preasignada
                break
            if fin < inicio or tx not in (0, 1):
                return {"error": "fila inválida"}
            tipo = "tx" if tx else "rx"
            if codigo and tipo not in primero and not (tx and codigo == 1):
                dato = {"codigo": codigo, "fin_ns": fin}
                if tx and anterior and anterior[0] == 0:
                    dato["desde_rx_us"] = round((inicio - anterior[1]) / 1000, 1)
                primero[tipo] = dato
            anterior = tx, fin
    if not anterior:
        return {"error": "sin muestras"}
    if "rx" in primero and "tx" in primero:
        primero["rx_menos_tx_us"] = round((primero["rx"]["fin_ns"] - primero["tx"]["fin_ns"]) / 1000, 1)
    return primero


def diagnosticar(d):
    e, h, m, u, p = (leer(d, f) for f in
                     ("enb.log", "hitos.txt", "mme.log", "modem.log", "s1ap.txt"))
    eventos = {}
    lineas = {}
    for nombre, patron in PATRONES.items():
        hits = list(patron.finditer(e))
        if hits:
            eventos[nombre] = len(hits)
            lineas[nombre] = e.count("\n", 0, hits[0].start()) + 1
    # Una respuesta S1 genera varias líneas. Se representa como presencia.
    if "S1" in eventos:
        eventos["S1"] = 1
    estados = list(map(int, CEREG.findall(u)))
    csq = [int(n) for n in re.findall(r"\+CSQ:\s*(\d+)\b", u) if int(n) <= 31]
    cpsi = re.findall(r"\+CPSI:\s*(NO SERVICE|LTE NB-IOT|LTE CAT-NB1|NB-IOT|LTE)\b", u, re.I)
    rx = recepcion(e)
    nic = red(d)
    rc = re.findall(r"rf-run terminó con código (\d+)", h)
    rc = int(rc[-1]) if rc else None
    fin = re.search(r"Sesión cortada por límite de (\d+) s", e)
    revision = re.search(r"^([0-9a-f]{40})$", leer(d, "revision.txt"), re.M)
    nas = re.findall(r"\bAttach (request|reject|complete)\b", m, re.I)
    nas = [v.lower() for v in nas]
    pcap = re.findall(r"\bEMMAttach(Request|Reject|Complete)\b", p)
    if not nas or (nas[-1] == "request" and pcap and pcap[-1] in ("Complete", "Reject")):
        nas = [v.lower() for v in pcap]
    causa = re.findall(r"causa EMM: (\d{1,3})\b", p)
    tramo = next((k for k in ("RRC completo", "Msg4 programado", "Msg3 en MAC",
                              "Msg3 previsto", "RAR en PHY", "RAR programado",
                              "NPRACH", "S1") if k in eventos), "sin hito confirmado")
    # El MME puede tener otros abonados. No atribuir Attach a un módem por coincidencia temporal.
    docker = re.search(r"exit=(\d+) oom=(true|false)", leer(d, "contenedor.txt"))
    if docker and docker[2] == "true":
        estado, accion = "MEMORIA AGOTADA", "Docker confirmó OOM. Revisar RAM disponible y límites del contenedor."
    elif "ABORTADO:" in h:
        estado, accion = "BARRIDO BLOQUEADO", "Revisar barrido.txt. Mantener la radio apagada."
    elif "RF BLOQUEADA" in e:
        estado, accion = "PLAN BLOQUEADO", "Revisar los FAIL de rf-check antes de otra sesión."
    elif rx:
        estado = "RX " + rx["motivo"]
        accion = {
            "OVERFLOW": "Contrastar pérdidas de la NIC y carga de la PC con la prueba de tiempo real.",
            "TIMEOUT": "Comprobar enlace y disponibilidad del X300 tras detener el eNB.",
            "RX retry deadline": "Se agotó el plazo de lectura. Comparar con la medida de tiempo real sin USRP.",
            "timestamp discontinuity": "Hay un salto de marcas de tiempo. Revisar NIC y continuidad del flujo RX.",
        }.get(rx["motivo"], "Revisar [recv] X300 y los contadores de la NIC antes de repetir.")
    elif "Error setting thread priority" in e or "Error setting processor affinity" in e:
        estado, accion = "PLANIFICACIÓN", "Comprobar SYS_NICE y los ajustes del host."
    elif "aborto" in eventos or "OAI abortó" in h:
        estado, accion = "ABORTO OAI", "Revisar el primer error en enb.log y el estado del contenedor."
    elif rc is not None and (rc != 124 or not fin):
        estado, accion = "FIN ANTICIPADO", "Revisar el final de enb.log y el código de salida de Docker."
    elif not e:
        estado, accion = "SIN LOG DEL ENB", "Revisar hitos.txt y la preparación de la sesión."
    elif "S1" not in eventos:
        estado, accion = "S1 SIN CONFIRMAR", "Verificar la respuesta S1 Setup, la red del MME y el PLMN."
    elif nas and nas[-1] == "reject":
        estado, accion = "ATTACH RECHAZADO", "Consultar la causa EMM y el MME antes de cambiar ajustes de radio."
    elif nas and nas[-1] == "complete":
        estado, accion = "ATTACH COMPLETO EN RED", "Correlacionar con CEREG y la SIM de prueba. Verificar datos por separado."
    elif nas or "InitialUEMessage" in m:
        estado, accion = "NAS SIN CIERRE", "Revisar autenticación, respuesta del MME y captura S1AP."
    elif estados and estados[-1] in (1, 5):
        estado, accion = "REGISTRO SEGÚN MÓDEM", "Verificar PLMN y Attach en el MME de esta prueba."
    elif estados and estados[-1] == 3:
        estado, accion = "DENEGADO SEGÚN MÓDEM", "Revisar la red seleccionada y el rechazo en el MME."
    elif "RRC completo" in eventos:
        estado, accion = "RRC SIN NAS CONFIRMADO", "Buscar InitialUEMessage y verificar la captura S1AP."
    elif "Msg4 programado" in eventos:
        estado, accion = "MSG4 SIN CIERRE RRC", "Revisar MSG4DCI, HARQ y RRCConnectionSetupComplete."
    elif "Msg3 en MAC" in eventos:
        estado, accion = "MSG3 SIN MSG4 CONFIRMADO", "Revisar la planificación de Msg4 y la respuesta RRC."
    elif "Msg3 no reconocido por RRC" in eventos:
        estado, accion = "MSG3 NO RECONOCIDO", "Contrastar la PDU de MAC y la decodificación UL-CCCH. NPUSCH OK por sí solo no valida Msg3."
    elif "RAR programado" in eventos or "RAR en PHY" in eventos or "Msg3 previsto" in eventos:
        estado, accion = "MSG3 SIN CONFIRMAR", "Comparar RAR, ventana Msg3 y CRC NPUSCH. La recepción del RAR por el módulo sigue sin probarse."
    elif "NPRACH" in eventos:
        estado, accion = "NPRACH SIN RAR", "Revisar recursos y planificación de RAR en el eNB."
    elif not estados:
        estado, accion = "SIN SONDEO CEREG", "Revisar modem.log, puerto, mpremote y ventana disponible tras S1."
    else:
        estado, accion = "SIN NPRACH OBSERVADO", "Contrastar CEREG, CPSI, banda y PLMN con una medición independiente de la celda."
    avisos = []
    racha = max((m.end() - m.start() for m in RACHA_L.finditer(e)), default=0)
    if racha:
        avisos.append(f"Ráfaga de {racha} marcas L consecutivas de UHD. "
                      "Revisar temporización TX y contrastar con RX y los contadores de Ethernet.")
    if "RADIO FALSA" in e or "[INJ] periodo" in e:
        avisos.append("Simulación detectada. No acredita recepción por USRP.")
    if "apagado sin confirmar" in h:
        avisos.append("Apagado sin confirmar. Revisar eNB y módem inmediatamente.")
    if rc is None:
        avisos.append("Sin código de cierre de rf-run.")
    if not p or "sin captura" in p or "no decodificable" in p or "sin mensajes" in p or "ERROR" in p:
        avisos.append("Captura ausente, parcial o sin decodificación S1AP verificable.")
    if "complete" in nas and "Detach request" in m:
        avisos.append("También se observó Detach. Verificar la secuencia en el MME.")
    if "RA sin espacio" in eventos:
        avisos.append("OAI recicló plantillas de acceso aleatorio. Revisar los intentos pendientes.")
    if "NPUSCH OK en PHY" in eventos and "Msg3 en MAC" not in eventos:
        avisos.append("NPUSCH OK sin confirmación de Msg3 en MAC.")
    if "marked NB-IoT" not in m:
        avisos.append("Sin marca NB-IoT confirmada en el MME.")
    inicio = re.search(r"(?m)^(\d\d):(\d\d):(\d\d) inicio de emisi", h)
    cierre = re.search(r"(?m)^(\d\d):(\d\d):(\d\d) (?:OAI abortó|rf-run terminó)", h)
    def segundos(t):
        return 3600 * int(t[1]) + 60 * int(t[2]) + int(t[3])
    duracion = (segundos(cierre) - segundos(inicio)) % 86400 if inicio and cierre else None
    return dict(traza=traza_uhd(d / "nb-trace.bin"), racha_l_max=racha, docker_exit=int(docker[1]) if docker else None, duracion_s=duracion, estado=estado, accion=accion, hito=tramo, eventos=eventos, lineas_enb=lineas,
                rx=rx, nic=nic, codigo=rc, limite_s=int(fin[1]) if fin and rc == 124 else None,
                cpsi=cpsi[-1].upper() if cpsi else None,
                cereg=estados[-1] if estados else None, estados=sorted(set(estados)),
                csq_rango=[min(csq), max(csq)] if csq else None,
                attach=nas[-1] if nas else None, causa_emm=int(causa[-1]) if causa else None,
                revision=revision[1] if revision else None, avisos=avisos)


def informe(x):
    yield "Diagnóstico de campo | " + x["estado"]
    for aviso in x["avisos"]:
        yield "Aviso: " + aviso
    traza = x.get("traza")
    if traza is not None:
        yield "Traza UHD (tiempos del host, TX asíncrona): " + str(traza)
    yield "Primero: " + x["accion"]
    yield "Etapa más avanzada observada en el eNB: " + x["hito"]
    yield "Eventos del eNB (cantidad y primera línea):"
    for k, n in x["eventos"].items():
        yield "  {} = {} (L{})".format(k, n, x["lineas_enb"][k])
    if x["rx"]:
        yield "RX: " + json.dumps(x["rx"], ensure_ascii=False)
    nic = x["nic"]
    yield "NIC: " + ("sin medición comparable" if nic is None else
                     (str(nic) if nic else "sin incrementos en los contadores comparables"))
    yield "CEREG último={} vistos={} | CSQ 0–31={} | Attach={} | causa EMM={}".format(
        x["cereg"], x["estados"], x["csq_rango"], x["attach"], x["causa_emm"])
    yield "CPSI último: {}".format(x["cpsi"])
    yield "Salida del contenedor: {}".format(x["docker_exit"])
    yield "rf-run={} | duración del proceso (s)={} | límite alcanzado (s)={} | OAI={}".format(
        x["codigo"], x["duracion_s"], x["limite_s"], x["revision"])
    yield "None = sin evidencia. Eventos agregados de la sesión, sin atribución a una SIM."


def vivo(d):
    vistos = set()
    ultimo = None
    archivos = {}
    while True:
        for nombre in ("enb.log", "modem.log"):
            if nombre not in archivos:
                if not (d / nombre).is_file():
                    continue
                archivos[nombre] = (d / nombre).open(errors="replace")
            f = archivos[nombre]
            while True:
                pos = f.tell()
                linea = f.readline()
                if nombre == "enb.log" and "UHD L" not in vistos and RACHA_L.search(linea):
                    vistos.add("UHD L")
                    print("eNB | Ráfaga de marcas L de UHD. Revisar temporización TX.", flush=True)
                if not linea.endswith("\n"):
                    f.seek(pos)
                    break
                linea = ANSI.sub("", linea)
                if nombre == "modem.log":
                    for estado in CEREG.findall(linea):
                        if estado != ultimo:
                            print("Módem | CEREG " + estado, flush=True)
                            ultimo = estado
                else:
                    for k, patron in PATRONES.items():
                        if k not in vistos and patron.search(linea):
                            vistos.add(k)
                            print("eNB |", k, recepcion(linea) if k == "X300" else "", flush=True)
        time.sleep(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("sesion", type=Path)
    parser.add_argument("--vivo", action="store_true")
    args = parser.parse_args()
    if args.vivo:
        vivo(args.sesion)
    datos = diagnosticar(args.sesion)
    (args.sesion / "diagnostico.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n")
    texto = "\n".join(informe(datos)) + "\n"
    (args.sesion / "diagnostico.txt").write_text(texto)
    print(texto, end="")
