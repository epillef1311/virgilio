"""Private local samples. No raw SMART records, mount names or host identities."""
import json
import os
from .smart import STATES, number

DAY = 86400
SERVICES = ('Jellyfin','qBittorrent','Samba')


def report(path, now):
    if path is None:
        return {'status':'off'}
    try:
        with path.open('rb') as stream:
            raw = stream.read(8193)
        if len(raw)>8192:
            raise ValueError
        payload = json.loads(raw)
        ts, entries = payload['ts'], payload['disks']
        if type(ts) is not int or ts > now or not isinstance(entries,list) or not 1 <= len(entries) <= 8:
            raise ValueError
        if now-ts > 900:
            return {'status':'stale','ts':ts}
        disks = []
        for item in entries:
            if item['status'] not in STATES:
                raise ValueError
            disks.append(dict(status=item['status'], temp=number(item.get('temp'),-50,200),
                              hours=number(item.get('hours'),0,10**7)))
        return dict(status='ok', ts=ts, disks=disks)
    except FileNotFoundError:
        return {'status':'missing'}
    except PermissionError:
        return {'status':'denied'}
    except (OSError, TypeError, ValueError, KeyError, RecursionError):
        return {'status':'error'}


def volumes():
    rows = []
    seen = set()
    for label, path in [('Sistema','/'), ('Dados','/srv'), ('Logs','/var/log')]:
        try:
            device = os.stat(path).st_dev
            if device in seen:
                continue
            stat = os.statvfs(path)
            scale = stat.f_frsize/2**30
            used = (stat.f_blocks-stat.f_bfree)*scale
            free = max(0,stat.f_bavail)*scale
            rows.append(dict(label=label, used=used, free=free))
            seen.add(device)
        except OSError:
            rows.append(dict(label=label, used=None, free=None))
    return rows


def save(db, now, metrics, storage, smart_path):
    history = metrics.get('history') or []
    cpu = history[-1][0] if history else None
    if cpu is not None and not 0 <= cpu <= 100:
        cpu = None
    ram = metrics.get('ram')
    if ram and not 0 <= ram[0] <= ram[1]:
        ram = None
    ram_pct = 100*ram[0]/ram[1] if ram and ram[1]>0 else None
    checks = metrics.get('services') or []
    services = [checks[i] if i<len(checks) and type(checks[i]) is bool else None
                for i in range(len(SERVICES))]
    latest = dict(cpu=cpu, temp=metrics.get('temp'), ram=ram, uptime=metrics.get('uptime'),
                  services=services, volumes=storage, smart=report(smart_path, now))
    db.execute("DELETE FROM state WHERE key GLOB 'health:*' AND (seen<=? OR seen>?)",(now-DAY,now))
    db.executemany("INSERT OR REPLACE INTO state(key,value,seen) VALUES(?,?,?)", [
        ('resources:latest', json.dumps(latest), now),
        ('health:'+str(now//30), json.dumps([cpu,ram_pct,services]), now)])


def view(db, now):
    row = db.execute("SELECT seen,value FROM state WHERE key='resources:latest'").fetchone()
    current = json.loads(row[1]) if row else None
    status = 'empty'
    if row:
        if not 0 <= now-row[0] <= 100:
            status = 'stale'
        elif current['cpu'] is None and current['ram'] is None:
            status = 'error'
        elif current['cpu'] is None or current['ram'] is None or None in current['services']:
            status = 'partial'
        else:
            status = 'ok'
        if current['smart'].get('ts',now) < now-900:
            current['smart'] = {'status':'stale','ts':current['smart']['ts']}
    totals = [dict(up=0,total=0) for _ in SERVICES]
    bins = [([],[]) for _ in range(24)]
    for ts, value in db.execute("SELECT seen,value FROM state WHERE key GLOB 'health:*' AND seen>? AND seen<=?",
                                (now-DAY,now)):
        cpu, ram, checks = json.loads(value)
        bucket = bins[23-(now-ts)//3600]
        for values, val in zip(bucket,(cpu,ram)):
            if val is not None:
                values.append(val)
        for total, up in zip(totals,checks):
            if up is not None:
                total['total'] += 1
                total['up'] += int(up)
    def avg(values):
        return round(sum(values)/len(values),1) if values else None
    return dict(status=status, ts=row[0] if row else None, current=current,
                services=totals, hours=[dict(cpu=avg(a),ram=avg(b)) for a,b in bins])
