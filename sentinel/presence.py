"""Passive observations only. Neighbor cache entries can outlive a connection."""
import json
import subprocess

from .sources import MAC

WINDOW = 300
STALE = 100
RETENTION = 30 * 86400


def reachable(interface):
    try:
        raw = subprocess.check_output(
            ['ip','-j','-4','neigh','show','dev',interface,'nud','reachable'],
            timeout=3, stderr=subprocess.DEVNULL)
        entries = json.loads(raw)
        if not isinstance(entries, list):
            return None
        return {(r['lladdr'].lower(), r['dst']) for r in entries
                if 'REACHABLE' in r['state']}
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError, AttributeError):
        return None


def schema(db):
    db.execute("""CREATE TABLE presence(
        mac TEXT PRIMARY KEY, ips TEXT, observed INTEGER, confirmed INTEGER,
        status TEXT NOT NULL)""")
    db.execute("""CREATE TABLE activity(
        id INTEGER PRIMARY KEY AUTOINCREMENT, mac TEXT, ts INTEGER, kind TEXT, ips TEXT)""")
    db.execute('CREATE INDEX activity_device ON activity(mac,id)')
    db.execute('CREATE INDEX activity_time ON activity(ts)')


def healthy(db, now):
    sample = db.execute("SELECT value,seen FROM state WHERE key='presence'").fetchone()
    return bool(sample and sample[0]=='ok' and 0 <= now-sample[1] <= STALE)


def record(db, now, devices, evidence):
    continuous = healthy(db, now)
    db.execute("INSERT OR REPLACE INTO state VALUES('presence',?,?)",
               ('error' if evidence is None else 'ok',now))
    db.execute('DELETE FROM activity WHERE ts < ?', (now-RETENTION,))
    db.execute('DELETE FROM presence WHERE observed < ?', (now-RETENTION,))
    db.execute('UPDATE presence SET confirmed=NULL WHERE confirmed < ?', (now-RETENTION,))
    previous = {m:(ips,seen,last,state) for m,ips,seen,last,state in
                db.execute('SELECT mac,ips,observed,confirmed,status FROM presence')}
    for mac in devices.keys() | previous.keys():
        old, seen, last, state = previous.get(mac,(None,None,None,'unknown'))
        ips = old
        changes = []
        if mac in devices:
            ips = ','.join(sorted(devices[mac]))
            seen = now
            if old != ips:
                changes.append('ip' if old else 'observed')
        if evidence is None or not continuous:
            state = 'unknown'
        if evidence and any((mac,ip) in evidence for ip in devices.get(mac,())):
            if state != 'recent':
                changes.append('return' if state=='quiet' else 'first' if last is None else 'confirmed')
            state, last = 'recent', now
        elif state=='recent' and last is not None and now-last>=WINDOW:
            state='quiet'
            changes.append('quiet')
        if changes == ['observed','first']:
            changes = ['first']
        if changes or (old,seen,last,state) != previous.get(mac):
            db.execute('INSERT OR REPLACE INTO presence VALUES(?,?,?,?,?)',
                       (mac,ips,seen,last,state))
            db.executemany('INSERT INTO activity(mac,ts,kind,ips) VALUES(?,?,?,?)',
                           [(mac,now,kind,ips) for kind in changes])


def statuses(db, now):
    valid = healthy(db,now)
    return {mac:dict(state=status if valid else 'unavailable',confirmed=confirmed)
            for mac,status,confirmed in db.execute('SELECT mac,status,confirmed FROM presence')}


def history(db, mac, before=None):
    if not MAC.fullmatch(mac):
        raise ValueError
    cursor = int(before) if before else 2**63-1
    rows = db.execute("""SELECT id,ts,kind,ips FROM activity
        WHERE mac=? AND id<? ORDER BY id DESC LIMIT 26""",(mac,cursor)).fetchall()
    return dict(rows=rows[:25],next=rows[24][0] if len(rows)>25 else None)
