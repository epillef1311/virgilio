# <img src="docs/farol.svg" width="36" height="36" align="absmiddle" alt=""> VIRGILIO

[Português](README.md)

I built VIRGILIO to keep an eye on my home network and the Debian server running on my iMac. It started as a security lab with Wazuh.

I use the dashboard to see which devices have joined the network, investigate login attempts and check server health. Everything runs locally with Python and SQLite.

![VIRGILIO overview with sample data](docs/screenshots/pulso.png)

## Try it

With Python 3.13 and OpenSSL installed, run this from the project root.

```sh
python3 -I -B demo/demo.py
```

The terminal prints the local address, username and temporary password. The demo uses synthetic data and a self-signed certificate. Press Ctrl+C to stop it.

[Debian setup](docs/operations.en.md) · [Architecture](docs/architecture.en.md) · [Security](SECURITY.md) · [MIT license](LICENSE)
