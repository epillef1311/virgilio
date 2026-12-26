"""Private inbox and closed-period reports. No raw event text in either payload."""
import json

DAY = 86400
DELAY = 600  # let late journal windows settle before closing the UTC day
LIMIT = 60
LEVELS = {'Info':'informativos','Revisar':'revisar','Atenção':'atencao','Crítico':'criticos'}


def _get(db, key, default):
    row = db.execute('SELECT value FROM state WHERE key=?', (key,)).fetchone()
    return json.loads(row[0]) if row else default


def _put(db, key, value, ts):
    db.execute('INSERT OR REPLACE INTO state(key,value,seen) VALUES(?,?,?)',
               (key, json.dumps(value, separators=(',', ':')), ts))


def _close(db, end, days):
    start = end-days*DAY
    levels = dict(db.execute('SELECT level,count(*) FROM events WHERE ts>=? AND ts<? GROUP BY level',
                             (start,end)))
    actions = dict(db.execute('SELECT action,count(*) FROM incident_log WHERE ts>=? AND ts<? GROUP BY action',
                              (start,end)))
    slots = sum(_get(db, 'coverage:'+str(t), 0).bit_count() for t in range(start,end,DAY))
    if not slots and not levels and not actions:
        return
    coverage = 'full' if slots == days*288 else 'partial' if slots else 'unknown'
    totals = {field:levels.get(level,0) for level,field in LEVELS.items()}
    totals.update(eventos=sum(levels.values()), abertos=actions.get('open',0),
                  resolvidos=actions.get('resolve',0), descartados=actions.get('dismiss',0))
    _put(db, f'report:{days}:{end}', dict(days=days,end=end,coverage=coverage,totals=totals),end)


def tick(db, now):
    """One presence bit per five-minute interval. Safe to repeat after restart."""
    day = now//DAY*DAY
    key = 'coverage:'+str(day)
    mask = _get(db,key,0)
    updated = mask | (1 << ((now-day)//300))
    if mask != updated:
        _put(db,key,updated,day)
    end = (now-DELAY)//DAY*DAY
    last = _get(db,'schedule:reports',0)
    if last >= end:
        return
    for boundary in range(max(last+DAY,end-27*DAY),end+1,DAY):
        _close(db,boundary,1)
        if (boundary//DAY+3)%7 == 0 and boundary-7*DAY >= end-28*DAY:
            _close(db,boundary,7)
    db.execute("""DELETE FROM state WHERE
        (key GLOB 'coverage:*' AND seen<?) OR
        (key GLOB 'report:*' AND seen<=?) OR
        (key GLOB 'read:*' AND seen<?)""",(end-28*DAY,end-28*DAY,now-30*DAY))
    _put(db,'schedule:reports',end,now)


SOURCES = {'behavior','mac','inventory','ssh','cpu','file','Jellyfin','Samba','qBittorrent',
           'auth_jellyfin','auth_samba','auth_debian'}


def _items(db, now):
    # Query only fixed labels and navigation references, never titles or notes.
    rows = db.execute("""
        SELECT 'event', id, ts, level, code FROM events
        WHERE ts BETWEEN ? AND ? AND level IN ('Revisar','Atenção','Crítico')
        UNION ALL
        SELECT 'case', l.case_id, l.ts, i.severity, NULL FROM incident_log l
        JOIN incidents i ON i.id=l.case_id WHERE l.action='open' AND l.ts BETWEEN ? AND ?
        UNION ALL
        SELECT 'report', 0, seen+?, CASE WHEN key GLOB 'report:1:*' THEN 'daily' ELSE 'weekly' END, NULL
        FROM state WHERE key GLOB 'report:*' AND seen+? BETWEEN ? AND ?
        ORDER BY 3 DESC, 1, 2 DESC, 4 LIMIT ?
    """,(now-7*DAY,now,now-7*DAY,now,DELAY,DELAY,now-7*DAY,now,LIMIT))
    return [dict(key=f'{kind}:{ident}:{ts}:{level}',kind=kind,ts=ts,level=level,
                 source=code if code in SOURCES else '',
                 case=ident if kind=='case' else None,
                 end=ts-DELAY if kind=='report' else None)
            for kind,ident,ts,level,code in rows]


def inbox(db,user,now):
    seen = set(_get(db,'read:'+user,[]))
    items = _items(db,now)
    for item in items:
        item['read'] = item['key'] in seen
    reports = [json.loads(row[0]) for row in db.execute(
        "SELECT value FROM state WHERE key GLOB 'report:*' AND seen>? AND seen<=? ORDER BY seen DESC,key",
        (now-29*DAY,now-DELAY))]
    return dict(items=items,reports=reports)


def mark(db,user,data,now):
    keys = data.get('keys')
    if (set(data) != {'keys'} or not isinstance(keys,list) or not 1 <= len(keys) <= LIMIT
            or any(not isinstance(key,str) for key in keys)):
        raise ValueError
    with db:
        db.execute('BEGIN IMMEDIATE')
        valid = {item['key'] for item in _items(db,now)}
        if not valid.issuperset(keys):
            raise ValueError
        seen = set(_get(db,'read:'+user,[]))
        _put(db,'read:'+user,sorted(valid.intersection(seen.union(keys))),now)
        return inbox(db,user,now)
