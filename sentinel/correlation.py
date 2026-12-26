"""Evaluate new transitions inside the collector's existing SQLite transaction."""
import time
from . import incidents

# Name, threshold, window in seconds, severity, maximum threshold.
DEFAULTS = {
    'network': ('Dispositivos distintos em revisão', 3, 300, 'Média', 100),
    'services': ('Serviços distintos indisponíveis', 2, 300, 'Alta', 3),
    'ssh': ('Falhas de autenticação SSH', 5, 300, 'Alta', 500),
    'keys': ('Alteração em authorized_keys', 1, 0, 'Crítica', 1),
}


def schema(db):
    db.execute("""CREATE TABLE rules(
        rule TEXT PRIMARY KEY, enabled INTEGER, threshold INTEGER, window INTEGER,
        severity TEXT, revision INTEGER, actor TEXT, updated INTEGER)""")
    db.executemany("INSERT INTO rules VALUES(?,1,?,?,?,1,'Sentinel Home',0)",
                   [(key,*spec[1:4]) for key,spec in DEFAULTS.items()])
    db.execute("""CREATE TABLE signals(
        rule TEXT, subject TEXT, event INTEGER, ts INTEGER, PRIMARY KEY(rule,subject))""")
    db.execute("""CREATE TABLE automatic_cases(
        case_id INTEGER PRIMARY KEY REFERENCES incidents(id) ON DELETE CASCADE, rule TEXT)""")


def rules(db):
    rows = incidents.records(db.execute('SELECT * FROM rules ORDER BY rule'))
    return {r['rule']:dict(r,enabled=bool(r['enabled']),title=DEFAULTS[r['rule']][0],
                           maximum=DEFAULTS[r['rule']][4]) for r in rows}


def configure(db, key, data, actor):
    _, _, fixed, _, maximum = DEFAULTS[key]
    count, window = data['threshold'], data['window']
    if (type(count) is not int or not 1<=count<=maximum or type(window) is not int
            or type(data['enabled']) is not bool or type(data['revision']) is not int
            or data['severity'] not in incidents.LEVELS):
        raise ValueError
    if key in ('ssh','keys'):
        if window != fixed:
            raise ValueError
    elif not 60<=window<=86400 or window%60:
        raise ValueError
    with db:
        db.execute('BEGIN IMMEDIATE')
        changed = db.execute("""UPDATE rules SET enabled=?,threshold=?,window=?,severity=?,
            revision=revision+1,actor=?,updated=? WHERE rule=? AND revision=?""",
            (data['enabled'],count,window,data['severity'],actor,int(time.time()),key,data['revision']))
        if not changed.rowcount:
            raise FileExistsError
        db.execute('DELETE FROM signals WHERE rule=?',(key,))
    return rules(db)


def evaluate(db, now, config, transitions):
    for key, rule in config.items():
        fresh = transitions.get(key, [])
        if not rule['enabled']:
            continue
        db.execute('DELETE FROM signals WHERE rule=? AND ts<=?',(key,now-rule['window']))
        if not fresh:
            continue
        db.executemany('INSERT OR REPLACE INTO signals VALUES(?,?,?,?)',
                       [(key,subject,event,now) for subject,event in fresh])
        # Unlinked evidence only. Manual investigations take precedence.
        rows = db.execute("""SELECT s.event,s.ts FROM signals s
            JOIN events e ON e.id=s.event AND e.ts=s.ts
            LEFT JOIN incident_log l ON l.event=e.id AND l.event_ts=e.ts
            LEFT JOIN devices d ON d.id=e.device_id
            WHERE s.rule=? AND l.event IS NULL AND (s.rule!='network' OR d.trusted=0)
            ORDER BY s.ts,s.event""",(key,)).fetchall()
        active = db.execute("""SELECT i.id,i.revision FROM automatic_cases a
            JOIN incidents i ON i.id=a.case_id
            WHERE a.rule=? AND i.status IN ('open','investigate')""",(key,)).fetchone()
        # SSH already counts a rolling window. Never add overlapping samples.
        required = 1 if key=='ssh' else rule['threshold']
        if not active and len(rows)<required:
            continue
        actor = 'Motor · '+key
        reason = f"{rule['title']} · regra v{rule['revision']} · limite {rule['threshold']}"
        if rule['window']:
            reason += f" em {rule['window']//60} min"
        for event, ts in rows:
            data = dict(event=event,ts=ts,note=reason)
            if active:
                data.update(action='attach',id=active[0],revision=active[1])
            else:
                data.update(action='open',title=rule['title'],severity=rule['severity'])
            result = incidents.append(db,data,actor,now)
            if not active:
                db.execute('INSERT INTO automatic_cases VALUES(?,?)',(result[0],key))
            active = result
        db.execute('DELETE FROM signals WHERE rule=?',(key,))
