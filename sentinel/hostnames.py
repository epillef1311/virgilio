"""Resolve names only for neighbors already observed on the configured LAN."""
import ipaddress
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor


def clean(value):
    name = value.rstrip('.')
    if len(name) > 253 or name.lower() in ('localhost', 'unknown', 'localhost.localdomain'):
        return None
    if re.fullmatch(r'[0-9.]+', name):
        return None
    if all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', label)
           for label in name.split('.')):
        return name


def resolve(ip, router):
    commands = [['getent','-s','hosts:files','hosts',ip],
                ['getent','-s','hosts:mdns4','hosts',ip]]
    if router:
        commands.append(['dig','-r','@'+router,'+norecurse','+short',
                         '+tries=1','+time=1','-x',ip])
    for cmd in commands:
        try:
            result = subprocess.run(cmd, capture_output=True, timeout=2, text=True)
            if result.returncode:
                continue
            for line in result.stdout.splitlines():
                parts = line.split()
                if cmd[0]=='getent' and len(parts)>=2 and parts[0]==ip:
                    name = clean(parts[1])
                elif cmd[0]=='dig' and len(parts)==1:
                    name = clean(parts[0])
                else:
                    continue
                if name:
                    return name
        except (OSError, subprocess.TimeoutExpired, UnicodeError):
            continue
    return None


class Resolver:
    def __init__(self, lan, router=None):
        self.lan = lan
        self.router = router if router and ipaddress.IPv4Address(router) in lan else None
        self.due = {}

    def lookup(self, devices, now):
        active = {(mac, ip) for mac, ips in devices.items() for ip in ips
                  if ipaddress.IPv4Address(ip) in self.lan}
        self.due = {pair:t for pair,t in self.due.items() if pair in active}
        ready = sorted((self.due.get(pair,0),pair) for pair in active
                       if self.due.get(pair,0)<=now)[:4]
        found = {}
        if ready:
            with ThreadPoolExecutor(max_workers=4) as pool:
                jobs = {pair:pool.submit(resolve,pair[1],self.router) for _,pair in ready}
                for pair,job in jobs.items():
                    name = job.result()
                    self.due[pair] = now + (1800 if name else 300)
                    if name:
                        found[pair] = name
        return found


def save(db, devices, found, now):
    # Persist the last successful association, not a permanent device name.
    db.execute("DELETE FROM state WHERE key LIKE 'host:%' AND seen < ?", (now-30*86400,))
    for mac,ips in devices.items():
        key = 'host:'+mac
        old = db.execute('SELECT value FROM state WHERE key=?',(key,)).fetchone()
        if old and old[0].split(' ',1)[0] not in ips:
            db.execute('DELETE FROM state WHERE key=?',(key,))
        for ip in sorted(ips):
            if (mac,ip) in found:
                db.execute('INSERT OR REPLACE INTO state(key,value,seen) VALUES(?,?,?)',
                           (key,ip+' '+found[mac,ip],now))
                break
