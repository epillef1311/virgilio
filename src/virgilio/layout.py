"""Runtime files shared by the installer, packager and integrity monitor."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UNITS = 'imac-hub.service sentinel-backup.service sentinel-backup.timer'.split()
RUNTIME = ['deploy/systemd/'+name for name in UNITS]
RUNTIME += ['src/server.py','src/bootstrap.py','scripts/accounts.py','scripts/maintenance.py',
            'frontend/pages/security.html','frontend/pages/index.html','frontend/styles/security.css']
RUNTIME += ['src/virgilio/'+name+'.py' for name in (
    '__init__ access activity api behavior center correlation health hostnames incidents '
    'investigation layout monitor presence runtime smart sources storage').split()]
RUNTIME += ['frontend/scripts/'+name for name in (
    'app.js behavior.js cases.js center.js core.js dashboard.js devices.js events.js health.js '
    'investigation.js navigation.js rules.js theme.js').split()]
