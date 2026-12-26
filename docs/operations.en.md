# Operations

[Português](operations.md)

## First installation

Use Debian with systemd, Python 3.13 and SQLite, OpenSSL, iproute2 and access to `/srv`. Use a non-root user. The installer refuses existing installations. It creates private settings, a local administrator, a one-year self-signed certificate, code and user units. It does not start services automatically.

Run `ip -br link` to identify your network interface. Replace `eth0` with its name. For a loopback-only setup, run the following commands from the project root.

For a trusted LAN, add `--host` with the server IPv4 address and `--network` with the narrowest required network range to the installer command. The certificate covers only the specified IP.

~~~sh
python3 -B -m unittest -v
python3 -I -B scripts/install.py --interface eth0
cd ~/.local/share/imac-hub
python3 -I -B scripts/maintenance.py preflight
systemctl --user daemon-reload
systemctl --user enable --now imac-hub.service
systemctl --user status imac-hub.service
~~~

Open <https://127.0.0.1:8787/seguranca> on the server. If you used `--host`, replace `127.0.0.1` with that address. Verify the certificate locally before trusting it and plan renewal before it expires. Keep the private key secret. Do not forward the port to the internet.

The `~/.config/imac-hub` directory contains `hub.env`, `accounts.json`, `cert.pem` and `key.pem`. Set permissions to `0700` for private directories and `0600` for files. State lives in `~/.local/state/sentinel-home`. To create another account, run `python3 -I -B scripts/accounts.py` from the installation directory and restart the service. This ends all active sessions.

## Optional collectors

The base installer does not grant journal or raw disk access. Unconfigured sources can show unavailable. The example units for SSH, service activity and SMART need separate administrator review. Keep scripts under administrator ownership. Journal readers publish only local counters to a dedicated group. Check the unit paths, group membership, local log formats and the SMART device allowlist before enabling any optional unit. Do not grant the Hub account direct disk or journal privileges.

## Backup and recovery

After the first successful collection, create a backup and list available copies.

~~~sh
cd ~/.local/share/imac-hub
systemctl --user start sentinel-backup.service
python3 -I -B scripts/maintenance.py list
~~~

Snapshots contain only the database. Keep code, credentials, units and configuration in a separate protected location.

### Verify a backup

In the installation directory, set `SNAP` to the path of a trusted backup from the list. Verify the file and test restoration in a new private directory. Protect the test copy and remove it after review.

~~~sh
python3 -I -B scripts/maintenance.py verify "$SNAP"
trial=$(mktemp -d)
python3 -I -B scripts/maintenance.py restore "$SNAP" "$trial/check"
~~~

### Schedule daily backups

Enable the timer after verifying the backup.

~~~sh
systemctl --user enable --now sentinel-backup.timer
systemctl --user list-timers sentinel-backup.timer
~~~

Use an active user manager for unattended operation. Check `loginctl show-user "$USER" -p Linger`. Backup runs at 03:15 UTC with up to five minutes of jitter. Seven successful UTC dates are kept.

### Recover a live installation

**Recovery replaces the current state. Changes made after the backup will disappear from the dashboard.** With authorization, pause edits and run `python3 -I -B scripts/maintenance.py recover "$SNAP" --stop-hub`.

The previous directory stays under `~/.local/state/recovery-*/previous`. The command attempts rollback if startup or two fresh samples fail. If interrupted, keep the service stopped, preserve both directories and restore the chosen complete directory as sentinel-home. Never mix SQLite sidecars from different copies. Verify HTTPS, collection and the next backup.

## Retention

Health samples last 24 hours. Behavioral comparisons use up to 14 days. Reports cover up to 28 days. Events, presence and closed cases have 30-day retention. Device audit entries expire after 90 days. Active cases and registered devices persist. Backups and deployment rollback folders may outlive these windows.

## Upgrading from v1.0

VIRGILIO is the new name for Sentinel Home. Version 1.1 keeps the unit names and data directories from v1.0. Do not run the first-time installer on an existing installation. Preserve your state and backups. Update the code and both the Hub and backup units together because the executables now live in `src/` and `scripts/`.

## Development

Run `python3 -B -m unittest -v` from the root. Install Gitleaks and
enable the hook with `git config core.hooksPath .githooks`. Create a clean
review copy with `python3 -I -B scripts/distribution.py ../virgilio-review`.
