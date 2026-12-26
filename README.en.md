# <img src="docs/farol.svg" width="36" height="36" align="absmiddle" alt=""> VIRGILIO

[Português](README.md)

I built VIRGILIO to monitor my home network and the Debian server on my iMac. The project grew out of a security lab I set up with Wazuh.

I wrote a Python collector that stores device activity, login attempts and server metrics in SQLite. The dashboard lets me trace an incident back to the event that triggered it. Everything runs locally.

![VIRGILIO overview with sample data](docs/screenshots/pulso.png)

[How I investigate SSH failures](docs/investigations/ssh-authentication.en.md) · [All four cases](docs/architecture.en.md#investigations) · [Threat model](docs/threat-model.en.md)

## Try it

With Python 3.13 and OpenSSL installed, run this from the project root.

```sh
python3 -I -B demo/demo.py
```

Open the HTTPS address printed in the terminal and sign in as `demo` with the temporary password. The demo uses a self-signed certificate and sample data. It runs on your computer without monitoring your network.

Open **Laboratório** in the Portuguese interface. Choose **Falhas SSH** and click **Iniciar coleta**. Step through the readings, investigate the incident and explain your decision. The exercise runs in memory. Press `Ctrl+C` in the terminal to stop the demo.

[How the lab works](docs/architecture.en.md#incident-lab)

[Debian setup](docs/operations.en.md) · [Architecture](docs/architecture.en.md) · [Access and permissions](docs/access.en.md) · [MIT license](LICENSE)
