# MicroPython. El resultado local de CASEND nunca se cuenta como entrega.
def udp_probe(token):
    def command(cmd, timeout=2200):
        response, _ = send_wait(cmd, timeout)
        print("UDP AT", cmd.split("=")[0], response)
        return response

    def wait_for(markers, timeout):
        start = time.ticks_ms()
        data = b""
        while time.ticks_diff(time.ticks_ms(), start) < timeout:
            if at.u.any():
                data += at.u.read() or b""
                if b"ERROR" in data:
                    return False
                if any(m in data for m in markers):
                    return True
            time.sleep_ms(20)
        return False

    if margen - time.ticks_diff(time.ticks_ms(), t0)/1000 < 35:
        print("UDP sin margen para enviar")
        return
    if "+CNACT: 1," not in command("AT+CNACT?"):
        command('AT+CNACT=1,"internet"', 4000)
        time.sleep(1)
        if "+CNACT: 1," not in command("AT+CNACT?"):
            print("UDP PDP inactivo")
            return
    for cmd in ("AT+CACID=0", 'AT+CASSLCFG=0,"ssl",0', 'AT+CASSLCFG=0,"protocol",1'):
        if "OK" not in command(cmd):
            print("UDP error de configuracion")
            return
    response = command('AT+CAOPEN=0,"10.58.0.1",7777', 5000)
    if "+CAOPEN: 0,0" not in response and not wait_for((b"+CAOPEN: 0,0",), 2500):
        print("UDP apertura fallida")
        return
    at.u.write("AT+CASEND=0,20\r\n")
    if not wait_for((b">", b"+CASEND: 0,20"), 3000):
        print("UDP sin solicitud de datos")
        return
    at.u.write(token.encode())
    if wait_for((b"+CASEND: 0,0,20", b"\r\nOK\r\n"), 4000):
        print("UDP aceptado por modem")
    else:
        print("UDP sin confirmacion local")
    command("AT+CACLOSE=0")
