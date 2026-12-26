"""Read-only investigation views over retained evidence."""
from . import api, behavior, incidents
from .sources import MAC

# A case decision has no device of its own. Match it only through linked evidence.
FEED = """
WITH feed(ts,source,ident,rev,kind,mac,action,message,level,case_id) AS (
 SELECT e.ts,1,e.id,0,
        CASE WHEN e.level IN ('Atenção','Crítico','Revisar') THEN 'alert' ELSE 'event' END,
        d.mac,e.code,e.message,e.level,l.case_id
 FROM events e LEFT JOIN devices d ON d.id=e.device_id
 LEFT JOIN incident_log l ON l.event=e.id AND l.event_ts=e.ts
 WHERE e.ts BETWEEN :start AND :end AND (:mac='' OR d.mac=:mac)
 UNION ALL
 SELECT ts,2,id,0,'presence',mac,kind,ips,NULL,NULL
 FROM activity WHERE ts BETWEEN :start AND :end AND (:mac='' OR mac=:mac)
 UNION ALL
 SELECT l.ts,3,l.case_id,l.revision,'case',l.mac,l.action,i.title,i.severity,l.case_id
 FROM incident_log l JOIN incidents i ON i.id=l.case_id
 WHERE l.ts BETWEEN :start AND :end AND (:mac='' OR l.mac=:mac OR
       (l.mac IS NULL AND l.case_id IN (SELECT case_id FROM incident_log WHERE mac=:mac)))
)
SELECT * FROM feed WHERE (:kind='' OR kind=:kind)
AND (ts,source,ident,rev)<(:ts,:source,:ident,:rev)
ORDER BY ts DESC,source DESC,ident DESC,rev DESC LIMIT 26
"""


def timeline(db, query, now):
    days = int(query.get('days',7))
    mac = query.get('mac','')
    kind = query.get('kind','')
    if days not in (1,7,14,30) or kind not in ('','event','alert','presence','case'):
        raise ValueError
    if mac and not MAC.fullmatch(mac):
        raise ValueError
    end, ts, source, ident, rev = now, now+1, 0, 0, 0
    if query.get('before'):
        end, ts, source, ident, rev = map(int,query['before'].split(':'))
        if not (0<=ts<=end<=now and 1<=source<=3 and ident>0 and rev>=0):
            raise ValueError
    args = dict(start=end-days*86400,end=end,mac=mac,kind=kind,ts=ts,
                source=source,ident=ident,rev=rev)
    rows = incidents.records(db.execute(FEED,args))
    for row in rows:
        row['key'] = ':'.join(map(str,(end,row['ts'],row['source'],row['ident'],row['rev'])))
    return dict(rows=rows[:25],next=rows[24]['key'] if len(rows)>25 else None)


def profile(db, mac, now):
    if not MAC.fullmatch(mac):
        raise ValueError
    device = next((d for d in api.devices(db) if d['mac']==mac),None)
    if device is None:
        raise ValueError
    data = behavior.view(db,now)
    risk = next((d for d in data['devices'] if d['mac']==mac),dict(score=None,days=0))
    signals = [a for a in data['alerts'] if a['mac']==mac]
    cases = incidents.records(db.execute("""SELECT id,title,status,severity,updated FROM incidents
        WHERE id IN (SELECT case_id FROM incident_log WHERE mac=?)
        ORDER BY updated DESC,id DESC LIMIT 10""",(mac,)))
    addresses = incidents.records(db.execute('''SELECT ts,ips FROM activity
        WHERE mac=? AND kind IN ('observed','first','ip') AND ips IS NOT NULL
        AND ts BETWEEN ? AND ? ORDER BY ts DESC,id DESC LIMIT 6''',(mac,now-30*86400,now)))
    return dict(device=device,risk=risk,signals=signals,cases=cases,addresses=addresses)
