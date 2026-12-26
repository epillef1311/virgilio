"""Private incident records. Evidence is captured from the database, never from the client."""
import time

ACTIVE = ('open', 'investigate')
CLOSED = ('resolve', 'dismiss')
LEVELS = ('Baixa', 'Média', 'Alta', 'Crítica')


def schema(db):
    db.execute("""CREATE TABLE incidents(
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
        severity TEXT NOT NULL, status TEXT NOT NULL, updated INTEGER NOT NULL,
        revision INTEGER NOT NULL)""")
    db.execute("""CREATE TABLE incident_log(
        case_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
        revision INTEGER NOT NULL, ts INTEGER NOT NULL, actor TEXT NOT NULL,
        action TEXT NOT NULL, note TEXT NOT NULL, event INTEGER, event_ts INTEGER,
        message TEXT, level TEXT, code TEXT, mac TEXT,
        PRIMARY KEY(case_id,revision), UNIQUE(event,event_ts))""")
    db.execute('CREATE INDEX incident_status ON incidents(status,id)')


def expire(db, now):
    cutoff = now - 30*86400
    db.execute("""DELETE FROM automatic_cases WHERE case_id IN
        (SELECT id FROM incidents WHERE status IN ('resolve','dismiss') AND updated<?)""", (cutoff,))
    db.execute("""DELETE FROM incident_log WHERE case_id IN
        (SELECT id FROM incidents WHERE status IN ('resolve','dismiss') AND updated<?)""", (cutoff,))
    db.execute("DELETE FROM incidents WHERE status IN ('resolve','dismiss') AND updated<?", (cutoff,))


def records(cursor):
    keys = [column[0] for column in cursor.description]
    return [dict(zip(keys, row)) for row in cursor]


def listing(db, status='', before=None, text='', severity='', origin=''):
    if status and status not in ACTIVE+CLOSED:
        raise ValueError
    limit = int(before) if before else 2**63-1
    if origin not in ('', 'automatic', 'manual') or severity and severity not in LEVELS:
        raise ValueError
    rows = records(db.execute("""SELECT i.*,l.code,l.mac,a.rule,
        (SELECT count(*) FROM incident_log WHERE case_id=i.id AND event IS NOT NULL) AS evidence
        FROM incidents i JOIN incident_log l ON l.case_id=i.id AND l.revision=1
        LEFT JOIN automatic_cases a ON a.case_id=i.id WHERE i.id<? AND (?='' OR i.status=?)
        AND (?='' OR i.severity=?)
        AND (?='' OR (a.rule IS NOT NULL)=(?='automatic'))
        AND instr(lower(printf('INC-%05d ',i.id)||i.title||' '||coalesce(l.code,'')),lower(?))>0
        ORDER BY i.id DESC LIMIT 26""",
        (limit,status,status,severity,severity,origin,origin,text)))
    return dict(rows=rows[:25],next=rows[24]['id'] if len(rows)>25 else None)


def detail(db, ident):
    cases = records(db.execute('SELECT i.*,a.rule FROM incidents i LEFT JOIN automatic_cases a ON a.case_id=i.id WHERE i.id=?',(ident,)))
    if not cases:
        raise ValueError
    case = cases[0]
    case['timeline'] = records(db.execute("""SELECT * FROM incident_log
        WHERE case_id=? AND revision<=? ORDER BY revision""",(ident,case['revision'])))
    return case


def write(db, data, actor):
    with db:
        db.execute('BEGIN IMMEDIATE')
        ident, _ = append(db, data, actor, int(time.time()))
        return detail(db, ident)


def append(db, data, actor, now):
    if not db.in_transaction:
        raise RuntimeError('An incident requires a transaction')
    action = data['action']
    note = data.get('note','').strip()
    if len(note)>1000 or (action in ('note',*CLOSED) and not note):
        raise ValueError
    evidence = (None,)*6
    if action in ('open','attach'):
        event, ts = data['event'], data['ts']
        if type(event) is not int or type(ts) is not int:
            raise ValueError
        evidence = db.execute("""SELECT e.id,e.ts,e.message,e.level,e.code,d.mac
            FROM events e LEFT JOIN devices d ON d.id=e.device_id
            WHERE e.id=? AND e.ts=?""",(event,ts)).fetchone()
        if not evidence:
            raise ValueError
        if db.execute('SELECT 1 FROM incident_log WHERE event=? AND event_ts=?',
                      (event,ts)).fetchone():
            raise FileExistsError
    if action=='open':
        title = data['title'].strip()
        if not 1<=len(title)<=120 or not title.isprintable() or data['severity'] not in LEVELS:
            raise ValueError
        ident = db.execute("""INSERT INTO incidents(title,severity,status,updated,revision)
            VALUES(?,?, 'open',?,1)""",(title,data['severity'],now)).lastrowid
        revision = 1
    else:
        ident = data['id']
        if type(ident) is not int or type(data['revision']) is not int:
            raise ValueError
        current = db.execute('SELECT status,revision FROM incidents WHERE id=?',(ident,)).fetchone()
        if not current or current[1]!=data['revision']:
            raise FileExistsError
        status, revision = current
        if (status not in ACTIVE or action not in ('note','attach','investigate',*CLOSED)
                or (action=='investigate' and status!='open')):
            raise ValueError
        revision += 1
        if action not in ('note','attach'):
            status = action
        db.execute('UPDATE incidents SET status=?,revision=?,updated=? WHERE id=?',
                   (status,revision,now,ident))
    db.execute("""INSERT INTO incident_log(case_id,revision,ts,actor,action,note,
        event,event_ts,message,level,code,mac) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
        (ident,revision,now,actor,action,note,*evidence))
    return ident, revision
