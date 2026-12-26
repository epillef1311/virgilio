import hashlib
from . import incidents, correlation

from .storage import change

# Adapted from android-soc-network-sensor/observer/soc-device-observer.
def is_private_mac(mac):
    return bool(int(mac.split(':', 1)[0], 16) & 0x02)


def collect(db, now, metrics, devices, known, files, failures):
    config = correlation.rules(db)
    transitions = {key: [] for key in config}
    cutoff = now - 30 * 86400
    incidents.expire(db, now)
    db.execute('DELETE FROM audit_log WHERE ts < ?', (now-90*86400,))
    db.execute('DELETE FROM events WHERE ts < ?', (cutoff,))
    db.execute("DELETE FROM state WHERE (key LIKE 'mac:%' OR key LIKE 'ip:%') AND seen < ?", (cutoff,))
    db.execute("""DELETE FROM devices WHERE trusted=0 AND name=''
                  AND NOT EXISTS(SELECT 1 FROM state WHERE key='mac:'||devices.mac)
                  AND NOT EXISTS(SELECT 1 FROM events WHERE device_id=devices.id)""")
    for mac in devices:
        if isinstance(devices, dict):
            db.execute('INSERT OR REPLACE INTO state(key,value,seen) VALUES(?,?,?)',
                       ('ip:'+mac, ','.join(sorted(devices[mac])), now))
        unknown = mac not in known
        db.execute("INSERT OR IGNORE INTO devices(mac,name,trusted) VALUES(?,'',0)", (mac,))
        label = 'Endereço local fora do inventário' if is_private_mac(mac) else 'Dispositivo fora do inventário'
        event = change(db, now, 'mac:' + mac, str(unknown),
               label if unknown else 'Dispositivo reconhecido',
               'Revisar' if unknown else 'Info', unknown)
        if event and unknown:
            transitions['network'].append((mac,event))
    for path in files:
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except FileNotFoundError:
            digest = 'missing'
        except PermissionError:
            digest = 'denied'
        event = change(db, now, 'file:' + str(path), digest, 'Alteração em ' + path.name)
        if event and path.name=='authorized_keys':
            transitions['keys'].append(('authorized_keys',event))
    for name, online in zip(('Jellyfin', 'qBittorrent', 'Samba'), metrics.get('services', [])):
        event = change(db, now, name, str(online), name + (' voltou' if online else ' indisponível'),
               'Info' if online else 'Atenção', not online)
        if event and not online:
            transitions['services'].append((name,event))
    if metrics.get('temp') is not None:
        hot = metrics['temp'] >= 85
        change(db, now, 'cpu', str(hot), 'CPU em 85 °C ou mais' if hot else 'CPU abaixo de 85 °C',
               'Atenção' if hot else 'Info', hot)
    if failures is not None:
        high = failures >= config['ssh']['threshold']
        event = change(db, now, 'ssh', str(high), f'{failures} falhas SSH em 5 min' if high else 'Falhas SSH abaixo do limite',
               'Atenção' if high else 'Info', high)
        if event and high:
            transitions['ssh'].append(('ssh',event))
    correlation.evaluate(db,now,config,transitions)
    recent = db.execute("""SELECT ts,level,message FROM events
                           WHERE code NOT GLOB 'auth_*' AND code!='behavior' ORDER BY ts DESC,id DESC LIMIT 6""").fetchall()
    return dict(ts=now, observed=len(devices), unknown=len(set(devices)-known),
                enrolled=len(known), ssh=failures, events=recent,
                checked=db.execute("SELECT count(*) FROM state WHERE key LIKE 'file:%' AND value NOT IN ('missing','denied')").fetchone()[0])
