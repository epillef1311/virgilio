"""Private queries. Never expose these rows through the LAN summary."""
import time
import csv
from functools import lru_cache
from pathlib import Path
from .monitor import is_private_mac
from .sources import MAC
from . import presence


@lru_cache(maxsize=1)
def registry():
    prefixes = {}
    for filename in ('oui.csv','mam.csv','oui36.csv'):
        path = Path.home()/'.local/share/ieee-oui'/filename
        try:
            with path.open(encoding='utf-8-sig') as source:
                for row in csv.DictReader(source):
                    prefixes[row['Assignment'].upper()] = row['Organization Name'].strip()
        except (OSError, KeyError, AttributeError, UnicodeError, csv.Error):
            continue
    return prefixes


def vendor(mac):
    if is_private_mac(mac):
        return None
    key = mac.replace(':','').upper()
    for size in (9,7,6):
        name = registry().get(key[:size])
        if name:
            return None if name.lower() in ('private','ieee registration authority') else name


def devices(db):
    activity = presence.statuses(db,int(time.time()))
    rows = db.execute("""
        WITH observed AS (SELECT substr(key,5) mac, seen FROM state WHERE key LIKE 'mac:%'),
        all_macs AS (SELECT mac FROM devices UNION SELECT mac FROM observed)
        SELECT a.mac,coalesce(d.name,''),coalesce(d.trusted,0),coalesce(d.revision,0),o.seen,p.value,h.value,h.seen
        FROM all_macs a LEFT JOIN devices d USING(mac) LEFT JOIN observed o USING(mac)
        LEFT JOIN state p ON p.key='ip:'||a.mac AND p.seen=o.seen
        LEFT JOIN state h ON h.key='host:'||a.mac AND p.value IS NOT NULL
        ORDER BY o.seen DESC,a.mac""")
    return [dict(mac=m,name=n,trusted=bool(t),revision=r,seen=s,
                 ips=ips.split(',') if ips else [],vendor=vendor(m),local=is_private_mac(m),
                 hostname=host.split(' ',1)[1] if host else None, hostname_seen=when,
                 presence=activity.get(m,dict(state='unknown',confirmed=None)))
            for m,n,t,r,s,ips,host,when in rows]


def register(db, data, actor):
    mac = data['mac'].lower()
    name = data['name'].strip()
    trust = data['trusted']
    rev = data['revision']
    if (not MAC.fullmatch(mac) or int(mac[:2],16) & 1 or mac=='00:00:00:00:00:00'
            or not name or len(name)>80 or not name.isprintable()
            or type(trust) is not bool or type(rev) is not int or rev<0):
        raise ValueError
    ts = int(time.time())
    with db:
        db.execute('BEGIN IMMEDIATE')
        old = db.execute('SELECT revision FROM devices WHERE mac=?',(mac,)).fetchone()
        if rev != (old[0] if old else 0):
            raise FileExistsError
        db.execute("""INSERT INTO devices(mac,name,trusted) VALUES(?,?,?)
            ON CONFLICT(mac) DO UPDATE SET name=excluded.name,trusted=excluded.trusted,
            revision=revision+1""", (mac,name,trust))
        db.execute('INSERT INTO audit_log VALUES(?,?,?,?,?,?)',(ts,actor,mac,name,trust,rev+1))
        db.execute("""INSERT INTO events(ts,level,message,code,device_id)
            SELECT ?,'Info','Cadastro atualizado','inventory',id FROM devices WHERE mac=?""",(ts,mac))
    return {'ok':True}


def audit(db, mac):
    if not MAC.fullmatch(mac):
        raise ValueError
    return db.execute("""SELECT ts,actor,name,trusted,revision FROM audit_log
                         WHERE mac=? ORDER BY revision DESC""",(mac,)).fetchall()


def overview(db, now):
    # Seven UTC calendar days, including today. Never depend on list pagination.
    start = (now // 86400 - 6) * 86400
    daily = db.execute('SELECT ts/86400,count(*) FROM events WHERE ts>=? AND ts<=? GROUP BY 1',
                       (start, now)).fetchall()
    levels = db.execute('SELECT level,count(*) FROM events WHERE ts>=? AND ts<=? GROUP BY 1',
                        (start, now)).fetchall()
    states = db.execute('SELECT status,count(*) FROM incidents GROUP BY status').fetchall()
    recent = db.execute('SELECT id,title,status,severity FROM incidents ORDER BY updated DESC,id DESC LIMIT 4')
    return dict(days=dict(daily), today=now//86400, levels=dict(levels), states=dict(states),
                recent=[dict(id=i,title=t,status=s,severity=v) for i,t,s,v in recent])


def history(db, q):
    where = ' WHERE ts>=? AND ts<?'
    args = [int(q.get('start',0)), int(q.get('end',2**40))]
    for field in ('level','code'):
        if q.get(field):
            where += ' AND '+field+'=?'
            args.append(q[field])
    if q.get('text'):
        where += ' AND instr(lower(message),lower(?))>0'
        args.append(q['text'])
    days = db.execute("SELECT date(ts,'unixepoch'),count(*) FROM events"+where+
                      ' GROUP BY 1 ORDER BY 1',args).fetchall()
    if q.get('before'):
        ts, ident = q['before'].split(':')
        where += ' AND (ts,id)<(?,?)'
        args.extend([int(ts),int(ident)])
    rows = db.execute('SELECT ts,id,level,message,code,(SELECT mac FROM devices WHERE id=events.device_id) FROM events'+where+
                      ' ORDER BY ts DESC,id DESC LIMIT 26',args).fetchall()
    cursor = '%d:%d'%rows[24][:2] if len(rows)>25 else None
    return dict(rows=rows[:25],days=days,next=cursor)
