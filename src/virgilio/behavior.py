"""Private rolling baselines. Never expose these samples through the public feed."""
import json
from statistics import median

from . import activity, presence

DAY = 86400
# Minimum meaningful increase, in percentage points, GiB/day or counts.
FLOORS = dict(cpu=25, ram=15, disk=2, samba=5, jellyfin=5, debian=5)
LABELS = dict(cpu='CPU', ram='RAM', disk='Disco do sistema', **activity.NAMES)
for service, name in activity.NAMES.items():
    FLOORS['auth_'+service] = 5
    LABELS['auth_'+service] = 'Autenticações · '+name

HOUR = 'Horário incomum de presença (+30)'
RETURN = 'Retorno após 7 dias sem confirmação (+45)'
POINTS = {HOUR:30, RETURN:45}


def read(db, key, default=None):
    row = db.execute('SELECT value FROM state WHERE key=?', (key,)).fetchone()
    return json.loads(row[0]) if row else default


def save(db, key, data, now):
    db.execute('INSERT OR REPLACE INTO state VALUES(?,?,?)',
               (key, json.dumps(data, separators=(',', ':')), now))


def alert(db, now, key, message, device=None):
    # At most one signal per metric or device reason per UTC day.
    marker = 'pattern:alert:'+key
    if read(db, marker) == now//DAY:
        return
    db.execute("""INSERT INTO events(ts,level,message,code,device_id)
                  VALUES(?,'Atenção',?,'behavior',?)""", (now, message, device))
    save(db, marker, now//DAY, now)


def measure(db, now):
    latest = read(db, 'resources:latest', {})
    cpu = latest.get('cpu')
    ram = latest.get('ram')
    ram = 100*ram[0]/ram[1] if ram and ram[1]>0 else None
    values = dict(cpu=cpu, ram=ram)
    used = next((v['used'] for v in latest.get('volumes',[]) if v['label']=='Sistema'), None)
    values['used'] = used
    past = read(db, 'pattern:slot:'+str(now//300-288), {})
    old = past.get('used')
    values['disk'] = used-old if used is not None and old is not None else None
    sources = activity.health(db, now)
    for key, source in sources.items():
        values[key] = source['count'] if source['status']=='ok' else None
        auth = 'auth_'+key
        values[auth] = None
        if source['status']=='ok':
            end = source['end']
            accepted = 'session' if key=='debian' else 'success'
            values[auth] = db.execute('''SELECT coalesce(sum(cast(value AS INTEGER)),0)
                FROM state WHERE (key GLOB ? OR key GLOB ?) AND seen>=? AND seen<?''',
                (f'bucket:{key}:{accepted}:*',f'bucket:{key}:failure:*',end-300,end)).fetchone()[0]
    return values, sources


def metrics(db, now):
    values, sources = measure(db, now)
    hour = now//3600*12
    history = []
    for day in range(1,15):
        start = hour-288*day
        rows = db.execute('SELECT value FROM state WHERE key IN ('+','.join(['?']*12)+')',
                          ['pattern:slot:'+str(start+i) for i in range(12)])
        history.append([json.loads(row[0]) for row in rows])
    result = {}
    for key, floor in FLOORS.items():
        baseline = []
        for samples in history:
            numbers = [s[key] for s in samples if s.get(key) is not None]
            if numbers:
                baseline.append(median(numbers))
        value = values[key]
        usual = median(baseline) if len(baseline)>=7 else None
        high = False
        if usual is not None and value is not None:
            spread = median(abs(n-usual) for n in baseline)
            high = value >= usual + max(floor, 4.5*spread)
            if high:
                alert(db, now, key, f'{LABELS[key]} acima do habitual · {value:.1f} vs {usual:.1f}')
        status = sources.get(key.removeprefix('auth_'),{}).get('status','ok' if value is not None else 'missing')
        result[key] = dict(value=value, usual=usual, days=len(baseline), high=high, status=status)
    save(db, 'pattern:slot:'+str(now//300), values, now)
    return result


def devices(db, now):
    valid = presence.healthy(db,now)
    if not valid:
        return
    for ident, mac, stamp in db.execute("""SELECT d.id,d.mac,p.confirmed FROM devices d
        JOIN presence p ON p.mac=d.mac WHERE p.confirmed BETWEEN ? AND ?""",(now-99,now)):
        day, hour = stamp//DAY, stamp//3600%24
        key = 'pattern:device:'+mac
        profile = read(db,key,dict(hours={},last=stamp))
        if stamp <= profile['last'] and profile['hours']:
            continue
        hours = {k:v for k,v in profile['hours'].items() if day-14<=int(k)<=day}
        previous = [bits for k,bits in hours.items() if int(k)<day]
        if len(previous)>=7:
            nearby = sum(1<<((hour+i)%24) for i in (-1,0,1))
            if not any(bits & nearby for bits in previous):
                alert(db,now,'hour:'+mac,HOUR,ident)
            if stamp-profile['last']>=7*DAY:
                alert(db,now,'return:'+mac,RETURN,ident)
        hours[str(day)] = hours.get(str(day),0) | (1<<hour)
        save(db,key,dict(hours=hours,last=stamp),now)


def tick(db, now):
    devices(db,now)
    if read(db,'pattern:latest',{}).get('ts',-300)//300 == now//300:
        return
    db.execute("DELETE FROM state WHERE key GLOB 'pattern:*' AND seen<?",(now-15*DAY,))
    save(db,'pattern:latest',dict(ts=now,metrics=metrics(db,now)),now)


def view(db, now):
    result = read(db,'pattern:latest',dict(ts=None,metrics={}))
    result['stale'] = result['ts'] is None or not 0<=now-result['ts']<420
    rows = db.execute("""SELECT e.id,e.ts,e.message,d.mac,l.case_id,i.status
        FROM events e LEFT JOIN devices d ON d.id=e.device_id
        LEFT JOIN incident_log l ON l.event=e.id AND l.event_ts=e.ts
        LEFT JOIN incidents i ON i.id=l.case_id
        WHERE e.code='behavior' AND e.ts BETWEEN ? AND ? ORDER BY e.ts DESC,e.id DESC""",
        (now-DAY, now))
    alerts, scores = [], {}
    for ident,ts,msg,mac,case,status in rows:
        alerts.append(dict(id=ident,ts=ts,msg=msg,mac=mac,case=case,status=status))
        if mac and status!='dismiss':
            scores[mac] = scores.get(mac,0)+POINTS.get(msg,0)
    ranking = []
    healthy = presence.healthy(db,now) and not result['stale']
    for mac,name in db.execute('SELECT mac,name FROM devices'):
        profile = read(db,'pattern:device:'+mac,dict(hours={}))
        days = sum(now//DAY-14<=int(k)<now//DAY for k in profile['hours'])
        score = min(100,scores.get(mac,0)) if days>=7 and healthy else None
        ranking.append(dict(mac=mac,name=name,days=days,score=score))
    result.update(alerts=alerts,devices=sorted(ranking,key=lambda d: -(d['score'] if d['score'] is not None else -1)))
    return result
