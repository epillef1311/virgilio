"""Private journal counters. Standalone relay and unprivileged report consumer."""
import json
import re
import subprocess
import time
from pathlib import Path

REPORT = Path('/run/sentinel-activity/report.json')
MATCHES = {
    'jellyfin': ['_SYSTEMD_UNIT=jellyfin.service'],
    'samba': ['_SYSTEMD_UNIT=smbd.service', '+', '_SYSTEMD_UNIT=samba.service'],
    'debian': ['_COMM=login', '_COMM=sudo', '_COMM=su', '_COMM=lightdm',
               '_COMM=gdm-password', '_COMM=sddm-helper'],
}
NAMES = {'jellyfin': 'Jellyfin', 'samba': 'Samba', 'debian': 'Debian'}
LABELS = {
    'success': 'Autenticações aceitas', 'failure': 'Autenticações recusadas',
    'playback': 'Reproduções encerradas', 'session': 'Sessões abertas',
    'sudo': 'Sessões sudo abertas', 'closed': 'Sessões encerradas',
}
ALLOWED = {
    'jellyfin': {'success', 'failure', 'playback'},
    'samba': {'success', 'failure', 'session'},
    'debian': {'session', 'failure', 'sudo', 'closed'},
}
STATES = {'ok', 'partial', 'empty', 'unknown', 'denied', 'error'}
WINDOW = 300
MAX_AGE = 100


def classify(source, message):
    """Return a fixed category only. Never return a fragment of the log."""
    if source == 'jellyfin':
        # Console logging can omit the logger name and use multiple bracketed fields.
        message = re.sub(r'\x1b\[[0-9;]*m', '', message).strip()
        message = re.sub(r'^(?:\[[^\]\r\n]{1,80}\]\s*){1,6}', '', message)
        if re.match(r'^(?:(?:[\w.]+\.)?UserManager:\s+)?Authentication request (?:for |without username)', message):
            if message.endswith(' has succeeded.'):
                return 'success'
            if any(word in message for word in (' has been denied', ' forbidden:', ' is not allowed ')):
                return 'failure'
        if re.match(r'^(?:(?:[\w.]+\.)?SessionManager:\s+)?(?:Playback (?:session )?stopped\b|'
                    r'User .{1,256} stopped playback of )', message, re.I):
            return 'playback'
    elif source == 'samba':
        try:
            record = json.loads(message[message.index('{'):])
        except (ValueError, RecursionError):
            return None
        if not isinstance(record, dict):
            return None
        kind = record.get('type')
        if kind not in ('Authentication', 'Authorization') or not isinstance(record.get(kind), dict):
            return None
        fields = record[kind]
        status = fields.get('status')
        if kind == 'Authorization':
            if str(fields.get('serviceDescription', '')).upper().startswith('SMB') and status in (None, 'NT_STATUS_OK'):
                return 'session'
        elif status == 'NT_STATUS_OK':
            return 'success'
        elif status in ('NT_STATUS_LOGON_FAILURE', 'NT_STATUS_WRONG_PASSWORD', 'NT_STATUS_NO_SUCH_USER',
                        'NT_STATUS_ACCOUNT_LOCKED_OUT', 'NT_STATUS_ACCOUNT_DISABLED', 'NT_STATUS_ACCESS_DENIED'):
            return 'failure'
    elif source == 'debian':
        match = re.match(r'pam_unix\((login|sudo|su|su-l|lightdm|gdm-password|sddm):(auth|session)\): (.*)', message)
        if match:
            service, stage, text = match.groups()
            if stage == 'auth' and text.startswith('authentication failure'):
                return 'failure'
            if stage == 'session':
                if text.startswith('session opened for user '):
                    return 'sudo' if service == 'sudo' else 'session'
                if text.startswith('session closed for user '):
                    return 'closed'


def aggregate(source, lines, end):
    # Closed minutes overlap across reads, so a delayed consumer can catch up.
    buckets = {}
    partial = len(lines) > 500
    for line in lines:
        try:
            record = json.loads(line)
            second = int(record['__REALTIME_TIMESTAMP']) // 1_000_000
            message = record['MESSAGE']
            if not isinstance(message, str):
                raise ValueError
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
            partial = True
            continue
        if not end-WINDOW <= second < end:
            continue
        kind = classify(source, message)
        if kind:
            key = (second//60*60, kind)
            buckets[key] = buckets.get(key, 0)+1
    status = 'partial' if partial else 'ok' if buckets else 'unknown' if lines else 'empty'
    return dict(status=status, rows=[[ts, kind, n] for (ts, kind), n in sorted(buckets.items())])


def read_source(source, end):
    try:
        # JSON mode can suppress the limited journal access diagnostic.
        probe = subprocess.run(['/usr/bin/journalctl', '--no-pager', '-n', '0', *MATCHES[source]],
                               capture_output=True, timeout=4, env={'LC_ALL': 'C'})
        if probe.returncode or probe.stderr.strip():
            denied = any(token in probe.stderr.lower() for token in
                         (b'permission', b'not seeing', b'access denied'))
            return dict(status='denied' if denied else 'error', rows=[])
        result = subprocess.run(
            ['/usr/bin/journalctl', '--no-pager', '--output=json', '--output-fields=MESSAGE',
             '--since=@'+str(end-WINDOW), '--until=@'+str(end-1)+'.999999', '-n', '501',
             *MATCHES[source]], capture_output=True, timeout=5, env={'LC_ALL': 'C'})
        warning = result.stderr.lower()
        if any(word in warning for word in (b'permission', b'not seeing', b'access denied')):
            return dict(status='denied', rows=[])
        if result.returncode or warning.strip():
            return dict(status='error', rows=[])
        return aggregate(source, [line for line in result.stdout.splitlines()
                                  if line.strip() and line != b'-- No entries --'], end)
    except PermissionError:
        return dict(status='denied', rows=[])
    except (OSError, subprocess.SubprocessError):
        return dict(status='error', rows=[])


def relay():
    while True:
        now = int(time.time())
        data = {source: read_source(source, now//60*60) for source in MATCHES}
        tmp = REPORT.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(ts=now, sources=data)), encoding='utf8')
        tmp.replace(REPORT)
        time.sleep(30)


def read_report(path, now):
    if path is None:
        return now, 'off', {}
    try:
        with path.open('rb') as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError
        payload = json.loads(raw)
        ts = payload['ts']
        if type(ts) is not int or ts > now or not isinstance(payload['sources'], dict):
            raise ValueError
        if now-ts > MAX_AGE:
            return now, 'stale', {}
        return ts, 'missing', payload['sources']
    except FileNotFoundError:
        return now, 'missing', {}
    except PermissionError:
        return now, 'denied', {}
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        return now, 'error', {}


def checked(source, data, end):
    status, rows = data['status'], data['rows']
    if status not in STATES or not isinstance(rows, list) or len(rows)>20:
        raise ValueError
    if (status == 'ok' and not rows) or (status not in ('ok', 'partial') and rows):
        raise ValueError
    total = 0
    seen = set()
    for stamp, kind, count in rows:
        if (type(stamp) is not int or stamp%60 or not end-WINDOW <= stamp < end
                or kind not in ALLOWED[source] or type(count) is not int or count < 1
                or (stamp, kind) in seen):
            raise ValueError
        seen.add((stamp, kind))
        total += count
    if total > 501:
        raise ValueError
    return status, rows


def ingest(db, now, path):
    """Run inside the collector transaction. Reconcile overlapping reports by minute."""
    ts, missing, sources = read_report(path, now)
    db.execute("DELETE FROM state WHERE key GLOB 'bucket:*' AND seen<?", (now-WINDOW-MAX_AGE-60,))
    for source in MATCHES:
        status, rows = missing, []
        if source in sources:
            try:
                status, rows = checked(source, sources[source], ts//60*60)
            except (KeyError, ValueError, TypeError):
                status, rows = 'error', []
        db.execute('INSERT OR REPLACE INTO state(key,value,seen) VALUES(?,?,?)',
                   ('source:'+source, json.dumps([status, sum(row[2] for row in rows)]), ts))
        for stamp, kind, count in rows:
            key = f'bucket:{source}:{kind}:{stamp}'
            old = db.execute('SELECT value FROM state WHERE key=?', (key,)).fetchone()
            if old and int(old[0]) >= count:
                continue
            delta = count - (int(old[0]) if old else 0)
            label = 'Sessões SMB autorizadas' if source=='samba' and kind=='session' else LABELS[kind]
            message = f'{NAMES[source]} · {label}: {delta}'
            if status == 'partial':
                message += ' · coleta parcial'
            db.execute('INSERT INTO events(ts,level,message,code) VALUES(?,?,?,?)',
                       (stamp, 'Revisar' if kind=='failure' else 'Info', message, 'auth_'+source))
            db.execute('INSERT OR REPLACE INTO state(key,value,seen) VALUES(?,?,?)', (key, str(count), stamp))


def health(db, now):
    result = {}
    for source in MATCHES:
        row = db.execute('SELECT value,seen FROM state WHERE key=?', ('source:'+source,)).fetchone()
        status, count = json.loads(row[0]) if row else ('missing', None)
        if row and status != 'off' and not 0 <= now-row[1] <= MAX_AGE:
            status = 'stale'
        result[source] = dict(status=status, count=count if status in ('ok','partial') else None,
                              end=row[1]//60*60 if row and status in ('ok','partial','empty','unknown') else None)
    return result


if __name__ == '__main__':
    relay()
