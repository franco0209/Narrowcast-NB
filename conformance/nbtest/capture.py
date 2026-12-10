"""Captura de paquetes desde un contenedor que comparte la red del MME (tcpdump de la imagen de Open5GS; sin privilegios en el host)."""
import subprocess, time, re, struct
IMAGE = "narrowcast-nb/open5gs:local"
DIAM_RAT = re.compile(rb"\x00\x00\x04\x08\x80\x00\x00\x10\x00\x00\x28\xaf\x00\x00\x03([\xec\xed])")   # AVP RAT-Type (1032) vendor 3GPP, 1004/1005

class Capture:
    def __init__(self, container="nb-mme"):
        self.container = container                         # contenedor en cuya red se captura (nb-mme: S6a/S11; nb-pgwc: Gx)
    def __enter__(self):
        subprocess.run("docker rm -f nb-cap >/dev/null 2>&1", shell=True)
        self.p = subprocess.Popen(f"docker run --rm --name nb-cap --net container:{self.container} --cap-add NET_RAW --entrypoint tcpdump {IMAGE} -i any -U -w - -s0 'sctp or port 2123'",
                                  shell=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        time.sleep(3); return self
    def __exit__(self, *a):
        time.sleep(1); subprocess.run("docker stop nb-cap >/dev/null 2>&1", shell=True)
        self.data = self.p.communicate()[0]
    def rats(self):
        """RAT types vistos: lista GTPv2 (6 = EUTRAN, 8 = NB-IoT) y lista Diameter (1004 / 1005)."""
        return {"gtp": gtp_create_session_rats(self.data),
                "diameter": [1004 + (m.group(1)[0] - 0xEC) for m in DIAM_RAT.finditer(self.data)], "bytes": len(self.data)}


def gtp_create_session_rats(pcap):
    """RAT Type (IE 82) de cada GTPv2-C Create Session Request (tipo 32) del pcap. Recorre pcap (linktype 276, Linux cooked v2: cabecera de 20 B) -> IPv4 -> UDP:2123 -> GTPv2 -> IEs."""
    if struct.unpack_from("<I", pcap, 20)[0] != 276: raise ValueError("se esperaba linktype 276 (Linux cooked v2)")
    out, off = [], 24
    while off + 16 <= len(pcap):
        incl = struct.unpack_from("<I", pcap, off + 8)[0]; pkt = pcap[off + 16: off + 16 + incl]; off += 16 + incl
        if len(pkt) < 20 + 20 + 8 or struct.unpack_from(">H", pkt, 0)[0] != 0x0800: continue      # SLL2 (20 B), IPv4
        ip = pkt[20:]; ihl = (ip[0] & 0xF) * 4
        if ip[9] != 17: continue
        sport, dport = struct.unpack_from(">HH", ip, ihl)
        if 2123 not in (sport, dport): continue
        g = ip[ihl + 8:]
        if len(g) < 12 or g[0] >> 5 != 2 or g[1] != 32: continue                                  # GTPv2, Create Session Request
        i = 4 + (4 if g[0] & 0x08 else 0) + 4                                                      # cabecera + TEID(opcional) + seq/spare
        end = min(len(g), 4 + struct.unpack_from(">H", g, 2)[0])
        while i + 4 <= end:
            t, ln = g[i], struct.unpack_from(">H", g, i + 1)[0]
            if t == 82 and ln == 1: out.append(g[i + 4])
            i += 4 + ln
    return out
