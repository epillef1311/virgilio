"""Interactive first install for a non-root Debian user. Never update live data."""
import argparse
import getpass
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

if __name__=='__main__':
    sys.path[:0] = [str(Path(__file__).resolve().parents[1]/p) for p in ('src','scripts')]

from distribution import ROOT, RUNTIME, UNITS, copy_files
from virgilio.access import account


def install(home, host, network, interface, user, password):
    host = ipaddress.IPv4Address(host)
    network = ipaddress.IPv4Network(network)
    if (host not in network or not network.prefixlen or host.is_unspecified or host.is_multicast
            or not re.fullmatch(r'[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,14}',interface)
            or not re.fullmatch(r'[A-Za-z0-9._-]{1,40}',user)):
        raise ValueError('Invalid host, network, interface or username')
    code = home/'.local/share/imac-hub'
    config = home/'.config/imac-hub'
    state = home/'.local/state/sentinel-home'
    units = home/'.config/systemd/user'
    destinations = [code,config,state,home/'.local/state/sentinel-backups']+[units/name for name in UNITS]
    if any(p.exists() or p.is_symlink() for p in destinations):
        raise FileExistsError('Existing installation. Refusing to overwrite.')
    credentials = {user:account(password,'admin')}
    for parent in (code.parent,config.parent,units):
        parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=code.parent) as tmp, tempfile.TemporaryDirectory(dir=config.parent) as cfg:
        stage = Path(tmp)/'code'
        copy_files(stage,RUNTIME)
        private = Path(cfg)/'config'
        private.mkdir(mode=0o700)
        settings = dict(line.split('=',1) for line in (ROOT/'config/hub.env.example').read_text().splitlines())
        settings.update(HUB_HOST=str(host),HUB_LAN=str(network),HUB_INTERFACE=interface,HUB_SHARES='',
                        HUB_TLS='1',HUB_SSH_RELAY='1',HUB_ACTIVITY_RELAY='0',HUB_SMART_RELAY='0')
        (private/'hub.env').write_text(''.join(f'{k}={v}\n' for k,v in settings.items()))
        (private/'accounts.json').write_text(json.dumps(credentials))
        subprocess.run(['openssl','req','-newkey','rsa:3072','-nodes','-x509','-days','365',
            '-subj','/CN=VIRGILIO','-addext',f'subjectAltName=IP:{host}',
            '-keyout',str(private/'key.pem'),'-out',str(private/'cert.pem')],check=True,stderr=subprocess.DEVNULL)
        for file in private.iterdir():
            file.chmod(0o600)
        stage.rename(code)
        private.rename(config)
        for name in UNITS:
            with (units/name).open('xb') as out:
                out.write((code/'deploy/systemd'/name).read_bytes())


if __name__=='__main__':
    os.umask(0o077)
    if sys.platform!='linux' or os.getuid()==0 or sys.version_info<(3,13):
        raise SystemExit('Use Debian with Python 3.13+ and a non-root user.')
    parser = argparse.ArgumentParser()
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--network',default='127.0.0.1/32')
    parser.add_argument('--interface',default='eth0')
    args=parser.parse_args()
    if not sys.stdin.isatty():
        raise SystemExit('Use an interactive terminal.')
    user = input('Admin: ').strip()
    password = getpass.getpass('Password (14–256): ')
    if password!=getpass.getpass('Repeat password: '):
        raise SystemExit('Passwords differ.')
    install(Path.home(),args.host,args.network,args.interface,user,password)
    print('Ready. Review the settings and follow docs/operations.md to start the services.')
