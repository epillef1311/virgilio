import ipaddress
import json
import re
import subprocess
import time

MAC = re.compile(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}')


def inventory_records(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    if (not isinstance(data, dict) or data.get('schema_version', 1) != 1
            or not isinstance(data.get('devices'), list)):
        raise ValueError('Invalid inventory')
    devices = {}
    for item in data['devices']:
        if not isinstance(item, dict) or not isinstance(item.get('mac'), str):
            raise ValueError('Invalid device')
        mac = item['mac'].lower()
        name = item.get('name', '')
        if not MAC.fullmatch(mac) or mac in devices or not isinstance(name, str):
            raise ValueError('Duplicate or invalid device')
        devices[mac] = name
    return devices


def inventory(path):
    return set(inventory_records(path))


def neighbors(rows, lan, device):
    result = {}
    for row in rows.splitlines()[1:]:
        ip, _, flags, mac, _, interface = row.split()
        mac = mac.lower()
        if (interface == device and int(flags, 16) & 2 and
                ipaddress.ip_address(ip) in lan and MAC.fullmatch(mac)
                and mac != '00:00:00:00:00:00'):
            result.setdefault(mac, set()).add(ip)
    return result


def ssh_report(path=None):
    import os
    unavailable = dict(failed=None, accepted=None)
    try:
        if path is not None:
            payload = json.loads(path.read_text(encoding='utf8'))
            if not 0 <= time.time()-payload['ts'] <= 100:
                raise ValueError
            status = payload['status']
            if status in ('denied','error'):
                return dict(status=status, **unavailable)
            if status not in ('ok','partial') or not all(
                    type(payload[k]) is int and 0<=payload[k]<=501 for k in unavailable):
                raise ValueError
            return dict(status=status,failed=payload['failed'],accepted=payload['accepted'])
        # JSON output suppresses journalctl's restricted-access diagnostic.
        probe = subprocess.run(['journalctl','-u','ssh.service','-n','0','--no-pager'],
                               capture_output=True,timeout=4,env={**os.environ,'LC_ALL':'C'})
        warning = probe.stderr.lower()
        if any(word in warning for word in (b'permission', b'not seeing', b'access denied')):
            return dict(status='denied', **unavailable)
        if probe.returncode or warning.strip():
            return dict(status='error', **unavailable)
        result = subprocess.run(
            ['journalctl', '-u', 'ssh.service', '--since=-5min', '-n', '501',
             '-o', 'json', '--output-fields=MESSAGE', '--no-pager'],
            capture_output=True, timeout=4, env={**os.environ, 'LC_ALL':'C'})
        err = result.stderr.lower()
        if any(word in err for word in (b'permission', b'not seeing', b'access denied')):
            return dict(status='denied', **unavailable)
        if result.returncode or err.strip():
            return dict(status='error', **unavailable)
        messages = [json.loads(line)['MESSAGE'] for line in result.stdout.splitlines()
                    if line.strip() and line != b'-- No entries --']
        return dict(status='partial' if len(messages)>500 else 'ok',
                    failed=sum(m.startswith(('Failed password ', 'Failed publickey ',
                                             'Failed keyboard-interactive')) for m in messages),
                    accepted=sum(m.startswith('Accepted ') for m in messages))
    except PermissionError:
        return dict(status='denied', **unavailable)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError):
        return dict(status='error', **unavailable)


if __name__ == '__main__':
    from pathlib import Path
    output = Path('/run/sentinel-ssh/report.json')
    while True:
        tmp = output.with_suffix('.tmp')
        tmp.write_text(json.dumps(dict(ts=int(time.time()), **ssh_report())),encoding='utf8')
        tmp.replace(output)
        time.sleep(30)
