# Narrowcast-NB

A private NB-IoT network built from open-source software, used as a **test bed for adding NB-IoT support to the Open5GS MME**.

```
NB-IoT module ~~ radio ~~ USRP + OpenAirInterface eNB ── Open5GS EPC (NB-IoT fork) ── MQTT ── web panel
```

## Scope

**In:** NB-IoT behaviour in the MME (eNB marking, RAT type, NB-S1 NAS timers, PSM, eDRX negotiation and related rules), a conformance bench with an emulated eNB/UE, a lab with the real OAI eNB and a fake radio, and field tests with a USRP and a commercial module.

**Out:** user data over NAS (full CP-CIoT), SCEF, non-IP, eDRX paging in the RAN.

**Current limit:** no module has registered over the air yet. See [CLAIMS](CLAIMS.md) for what is verified and what is not.

## Reproduce

```bash
git clone https://github.com/franco0209/Narrowcast-NB.git && cd Narrowcast-NB
cp .env.example .env && mkdir -p data && sudo modprobe sctp
docker compose build mme webui app && docker compose up -d
docker build -t narrowcast-nb/oai-nbiot:local docker/oai-nbiot
```

Full steps and expected output: [docs/reproduce.md](docs/reproduce.md).

## Documentation (in Spanish)

| Document | Content |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Topology, interfaces, what is real and what is simulated |
| [CLAIMS.md](CLAIMS.md) | Every technical claim with its nature, status and evidence |
| [docs/reproduce.md](docs/reproduce.md) | Install, lab and conformance bench |
| [docs/gap-analysis.md](docs/gap-analysis.md) | MME requirements: upstream vs. fork (detail in [docs/fork-mme](docs/fork-mme/README.md)) |
| [docs/oai-patches.md](docs/oai-patches.md) | What was changed in OAI and why |
| [docs/rf-safety.md](docs/rf-safety.md) | Transmission rules |
| [Field tests](docs/operacion/prueba-de-campo.md) and [conclusions](docs/operacion/conclusiones-campo.md) | Sessions with real radio |
| [CHANGELOG.md](CHANGELOG.md) | Changes |
| [docs/docencia](docs/docencia/README.md) | Concepts, panel, internals and earlier documents (not maintained as evidence) |

## Licences and attribution

Own code: MIT. Open5GS and its fork are AGPL-3.0; OpenAirInterface and srsRAN keep their own licences and are built from pinned commits. AI assistance (Claude) was used to write code and documentation.
