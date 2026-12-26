"""Isolated smartctl reader. Install a root-owned copy, never run from the Hub."""
import json
import os
import re
import subprocess
import time
from pathlib import Path

DEVICE = re.compile(r'/dev/(?:sd[a-z]+|nvme[0-9]+(?:n[0-9]+)?|hd[a-z]+)')
REPORT = Path('/run/sentinel-smart/report.json')
STATES = {'ok','failed','warning','error','unknown','standby','timeout','missing','denied','invalid'}


def number(value, low, high):
    return value if type(value) is int and low <= value <= high else None


def parse(raw, code):
    if code == 99:
        return {'status':'standby'}
    if code < 0 or not isinstance(raw, dict):
        return {'status':'error'}
    def field(group, name):
        info = raw.get(group)
        return info.get(name) if isinstance(info, dict) else None
    passed = field('smart_status', 'passed')
    if code & 8 or passed is False:
        status = 'failed'
    elif code & 7:
        status = 'error'
    elif code & 240 or field('nvme_smart_health_information_log', 'critical_warning'):
        status = 'warning'
    else:
        status = 'ok' if passed is True else 'unknown'
    return dict(status=status, temp=number(field('temperature','current'),-50,200),
                hours=number(field('power_on_time','hours'),0,10**7))


def probe(device):
    if not DEVICE.fullmatch(device):
        return {'status':'invalid'}
    try:
        result = subprocess.run(['/usr/sbin/smartctl','-j','-n','standby,99','-H','-A',device],
                                capture_output=True, timeout=12, env={'LC_ALL':'C'})
        return parse(json.loads(result.stdout or b'{}'), result.returncode)
    except subprocess.TimeoutExpired:
        return {'status':'timeout'}
    except FileNotFoundError:
        return {'status':'missing'}
    except PermissionError:
        return {'status':'denied'}
    except (OSError, ValueError, RecursionError):
        return {'status':'error'}


if __name__ == '__main__':
    devices = os.environ.get('SMART_DEVICES','').split()
    if not 1 <= len(devices) <= 8 or len(set(devices)) != len(devices):
        raise SystemExit('Configure 1 to 8 distinct devices')
    os.umask(0o027)
    disks = [probe(device) for device in devices]
    tmp = REPORT.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(ts=int(time.time()), disks=disks)), encoding='ascii')
    tmp.replace(REPORT)
