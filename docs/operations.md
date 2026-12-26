# Operação · Operations

## Primeira instalação · First install

Debian with systemd, Python 3.13 and SQLite, OpenSSL, iproute2 and a usable /srv directory. Use a non-root user. The installer refuses existing installations. It creates private settings, a local administrator, a one-year self-signed certificate, code and user units. It does not start services automatically.

Em uma conta comum, identifique a interface com `ip -br link`. Para a primeira execução use loopback. Substitua eth0 pelo nome da sua interface.

~~~sh
python3 -B -m unittest -v
python3 -I -B scripts/install.py --interface eth0
cd ~/.local/share/imac-hub
python3 -I -B scripts/maintenance.py preflight
systemctl --user daemon-reload
systemctl --user enable --now imac-hub.service
systemctl --user status imac-hub.service
~~~

Open https://127.0.0.1:8787/seguranca on the server. Verify the certificate locally before trusting it. Keep key.pem private. To install on a trusted LAN, specify the server IPv4 and a narrow network **during first installation** using --host and --network. Use the same address in the browser. The certificate covers that IP only. Plan replacement before expiry. Do not forward the port to the internet.

O diretório ~/.config/imac-hub contém hub.env, accounts.json, cert.pem e key.pem. Use 0700 nas pastas privadas e 0600 nos arquivos. O estado fica em ~/.local/state/sentinel-home. Para criar outra conta, execute `python3 -I -B scripts/accounts.py` e reinicie o serviço. A reinicialização encerra as sessões.

## Optional collectors

The base installer does not grant journal or raw disk access. Unconfigured sources can show unavailable. The example units for SSH, service activity and SMART need separate administrator review. Keep scripts under administrator ownership. Journal readers publish only local counters to a dedicated group. Check the unit paths, group membership, local log formats and the SMART device allowlist before enabling any optional unit. Do not grant the Hub account direct disk or journal privileges.

## Backup and recovery

After the first successful collection, verify the private copy before scheduling daily backups.

~~~sh
cd ~/.local/share/imac-hub
systemctl --user start sentinel-backup.service
python3 -I -B scripts/maintenance.py list
systemctl --user enable --now sentinel-backup.timer
systemctl --user list-timers sentinel-backup.timer
~~~

Use an active user manager for unattended operation. Check `loginctl show-user "$USER" -p Linger`. Backup runs at 03:15 UTC with up to five minutes of jitter. Seven successful UTC dates are kept. Snapshots contain the database only. Keep code, credentials, units and configuration in a separately protected recovery plan.

Defina SNAP com o caminho de uma cópia confiável. Confira primeiro em uma pasta privada nova. Proteja e remova a cópia de teste depois da revisão.

~~~sh
python3 -I -B scripts/maintenance.py verify "$SNAP"
trial=$(mktemp -d)
python3 -I -B scripts/maintenance.py restore "$SNAP" "$trial/check"
~~~

For an authorized recovery of an active installation, stop edits and run `python3 -I -B scripts/maintenance.py recover "$SNAP" --stop-hub`. This replaces the active state, including changes after the backup. The previous directory stays under ~/.local/state/recovery-*/previous. The command attempts rollback if startup or two fresh samples fail. If interrupted, keep the service stopped, preserve both directories and restore the chosen complete directory as sentinel-home. Never mix SQLite sidecars from different copies. Verify HTTPS, collection and the next backup.

## Retenção · Retention

Health samples last 24 hours. Behavioral comparisons use up to 14 days. Reports cover up to 28 days. Events, presence and closed cases have 30-day retention. Device audit entries expire after 90 days. Active cases and registered devices persist. Backups and deployment rollback folders may outlive these windows.

## Atualização a partir da v1.0

VIRGILIO é o novo nome do Sentinel Home. A v1.1 mantém os nomes das
unidades e os diretórios de dados da v1.0. Não use o instalador inicial
para atualizar uma instalação existente. Preserve o estado e os backups.
Substitua o código e as unidades do Hub e do backup em conjunto, pois
os executáveis agora ficam em src/ e scripts/.

## Development

Run `python3 -B -m unittest -v` from the root. Install Gitleaks and
enable the hook with `git config core.hooksPath .githooks`. Create a clean
review copy with `python3 -I -B scripts/distribution.py ../virgilio-review`.
