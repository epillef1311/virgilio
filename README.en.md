# Sentinel Home

[Português](README.md) · [Architecture](docs/architecture.md) · [Operations](docs/operations.md) · [Security](SECURITY.md)

A local investigation dashboard for a Debian home server. Follow an alert from a network observation to a device profile, inspect related evidence and document the incident decision. The interface is in Brazilian Portuguese.

![Pulso overview with synthetic devices and incidents](docs/pulso.png)

## Try it locally

Use Python 3.13 with SQLite and the OpenSSL CLI on your PATH.

~~~sh
python3 -I -B demo.py
~~~

Open the printed loopback HTTPS address. The next line contains a temporary username and password. The demo generates a self-signed certificate. Do not install it as a trusted root. Press Ctrl+C to exit. The demo uses a disposable database with five fictional devices and starts no host collectors. Samples are static and will age. Restart to reset.

## Follow an investigation

1. Filter **Linha do tempo** by alerts. Open a device profile and compare presence confirmations with address changes.
2. Review the factors behind the risk score. Devices are never blocked automatically.
3. Open a linked incident. Administrators can attach evidence, record notes, resolve a case or dismiss a false positive.
4. In **Central**, check period coverage before downloading aggregate CSV or JSON reports.

| Matrix timeline | Cyberpunk incidents |
| --- | --- |
| ![Synthetic timeline](docs/matrix.png) | ![Synthetic case list](docs/cyberpunk.png) |

## Deploy and test

Read the [Debian installation and recovery guide](docs/operations.md). Start on loopback. Keep the Hub off the public internet. Its summary is visible without login on the allowed network. Passive inventory only detects devices visible to the server. Behavioral analysis needs 7–14 days of observations. Journal and SMART collectors require separate setup.

~~~sh
python3 -B -m unittest -v
git config core.hooksPath .githooks
~~~

Install Gitleaks 8.30.1 before committing. Build a review copy with `python3 -I -B distribution.py ../sentinel-review`. Inspect the output before sharing. Only use synthetic fixtures and screenshots.

[MIT License](LICENSE) · Sentinel Home contributors
