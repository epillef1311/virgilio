import logging
import os
from pathlib import Path
import sqlite3
import time

from .monitor import collect
from . import activity, behavior, center, health, hostnames, presence, smart
from .sources import neighbors, ssh_report
from .storage import change, known, upgrade

from .layout import ROOT, RUNTIME

STATE = Path.home() / '.local/state/sentinel-home'
FILES = [ROOT / name for name in RUNTIME]
FILES += [Path('/etc/passwd'), Path('/etc/ssh/sshd_config'),
          Path.home() / '.ssh/authorized_keys', STATE / 'known_devices.json']


def run(metrics, publish, lan):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(STATE / 'events.db')
    db.execute('PRAGMA foreign_keys=ON')
    upgrade(db, STATE)
    activity_path = activity.REPORT if os.getenv('HUB_ACTIVITY_RELAY') == '1' else None
    smart_path = smart.REPORT if os.getenv('HUB_SMART_RELAY') == '1' else None
    resolver = hostnames.Resolver(lan, os.getenv('HUB_LOCAL_DNS'))
    while True:
        try:
            report = ssh_report(Path('/run/sentinel-ssh/report.json')
                                if os.getenv('HUB_SSH_RELAY')=='1' else None)
            interface = os.getenv('HUB_INTERFACE', 'eth0')
            devices = neighbors(Path('/proc/net/arp').read_text(), lan, interface)
            evidence = presence.reachable(interface)
            names = resolver.lookup(devices, time.monotonic())
            storage = health.volumes()
            sample = metrics()
            with db:
                db.execute('BEGIN IMMEDIATE')
                ssh_status = report['status']
                change(db,int(time.time()),'ssh:source',ssh_status,{
                    'ok':'Leitura SSH normalizada','denied':'Leitura SSH sem permissão',
                    'error':'Falha na leitura SSH','partial':'Leitura SSH parcial'
                }[ssh_status], 'Info' if ssh_status=='ok' else 'Atenção', ssh_status!='ok')
                snapshot = collect(db, int(time.time()), sample, devices, known(db), FILES, report['failed'])
                health.save(db, int(time.time()), sample, storage, smart_path)
                activity.ingest(db, int(time.time()), activity_path)
                hostnames.save(db,devices,names,int(time.time()))
                presence.record(db,int(time.time()),devices,evidence)
                snapshot['ssh_status'] = report['status']
                snapshot['ssh_accepted'] = report['accepted']
            publish(snapshot)
            try:
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    center.tick(db, int(time.time()))
            except sqlite3.Error:
                logging.exception('Periodic report unavailable')
            try:
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    behavior.tick(db, int(time.time()))
            except Exception:
                logging.exception('Behavior analysis unavailable')
        except Exception:
            logging.exception('VIRGILIO collection failed')
            publish({})
        time.sleep(30)
