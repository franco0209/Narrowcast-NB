"""Transporte SCTP con la biblioteca estandar (sin pysctp). S1AP exige PPID 18 (3GPP TS 36.412)."""
import socket, struct
SCTP_DEFAULT_SEND_PARAM = 10          # /usr/include/linux/sctp.h
S1AP_PPID = 18

class BenchError(Exception):
    """Fallo del banco o de una precondicion (no es una brecha del MME)."""

class SctpLink:
    def __init__(self, host, port=36412, timeout=8.0):
        self.s = socket.socket(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_SCTP)
        self.s.settimeout(timeout)
        # struct sctp_sndrcvinfo: stream, ssn, flags, (pad), ppid, context, ttl, tsn, cumtsn, assoc_id
        info = struct.pack("@HHHIIIIIi", 0, 0, 0, socket.htonl(S1AP_PPID), 0, 0, 0, 0, 0)
        self.s.setsockopt(socket.IPPROTO_SCTP, SCTP_DEFAULT_SEND_PARAM, info)
        try:
            self.s.connect((host, port))
        except OSError as e:
            raise BenchError(f"no se pudo abrir SCTP a {host}:{port}: {e}")
    def send(self, b): self.s.send(b)
    def recv(self):
        try:
            return self.s.recv(65535)
        except socket.timeout:
            raise BenchError("tiempo agotado esperando mensaje S1AP del MME")
    def close(self): self.s.close()
