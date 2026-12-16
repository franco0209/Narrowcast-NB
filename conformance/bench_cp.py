"""Banco local temporal CP2. No utiliza la SIM, el USRP o el MongoDB de campo."""
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def prepare(path, name):
    # Solo copia los servicios EPC y el provisionador. Nunca lee el .env del proyecto.
    text = (ROOT/"compose.yaml").read_text().replace("10.44.0.", "10.46.0.")
    compose = yaml.safe_load(text)
    compose["name"] = name
    compose["networks"]["epc"]["name"] = name+"-core"
    compose["volumes"]["mongo-data"]["name"] = name+"-mongo"
    keep = "mongo subscriber-provisioner mme hss pgwc pgwu sgwc sgwu pcrf".split()
    services = {k: compose["services"][k] for k in keep}
    compose["services"] = services
    for k, service in services.items():
        service["container_name"] = name+"-"+k
        if "build" in service:
            del service["build"]
            tag = "campo-cp2" if k == "mme" else "campo-f290f6a"
            service["image"] = "narrowcast-nb/open5gs:"+tag
    services["mme"]["environment"]["NARROWCAST_CP_PROBE"] = "1"
    (path/"compose.yaml").write_text(yaml.safe_dump(compose))
    shutil.copytree(ROOT/"provisioning", path/"provisioning")
    config = path/"config/open5gs"
    config.mkdir(parents=True)
    for f in (ROOT/"config/open5gs").glob("*.yaml"):
        data = f.read_text().replace("10.44.0.", "10.46.0.")
        if f.stem == "mme":
            data = data.replace("  network_name:", "  nbiot:\n    enb_id: [0xe00]\n    s1u_data: true\n  network_name:")
        (config/f.name).write_text(data)
    ue = dict(imsi="00101"+"0"*8+"72", k=secrets.token_hex(16), opc=secrets.token_hex(16))
    (path/"ue.json").write_text(json.dumps(ue))
    (path/".env").write_text(("SUBSCRIBER_IMSI={imsi}\nSUBSCRIBER_KEY={k}\nSUBSCRIBER_OPC={opc}\n"
                              "SUBSCRIBER_SQN=000000000010\nSUBSCRIBER_AMF=8000\n").format(**ue))


def main():
    name = "cpbench-"+secrets.token_hex(4)
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        prepare(path, name)
        dc = ["docker", "compose", "-p", name, "-f", str(path/"compose.yaml")]
        try:
            subprocess.run(dc+["up", "-d", "--no-build"], cwd=path, check=True)
            for _ in range(40):
                log = subprocess.run(["docker","logs",name+"-mme"], stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True)
                if "CONNECTED TO 'hss.localdomain'" in log.stdout:
                    break
                time.sleep(.5)
            else:
                raise RuntimeError("El MME de prueba no se conectó al HSS")
            time.sleep(2)
            subprocess.run([ROOT/"conformance/probe_cp.sh", "10.46.0.10", path/"ue.json",
                            name+"-pgwu"], cwd=path, check=True)
        finally:
            subprocess.run(dc+["down","-v"], cwd=path, check=True)


if __name__ == "__main__":
    main()
