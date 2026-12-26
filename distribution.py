"""Explicit release manifest. Never copy the development tree recursively."""
import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
UNITS = 'imac-hub.service sentinel-backup.service sentinel-backup.timer'.split()
RUNTIME = UNITS + 'server.py sentinel.py accounts.py maintenance.py security.html index.html'.split()
RUNTIME += ['sentinel/'+name+'.py' for name in (
    '__init__ access activity api behavior center correlation health hostnames incidents '
    'investigation monitor presence runtime smart sources storage').split()]
RUNTIME += ['ui/'+name for name in (
    'app.js behavior.js cases.js center.js core.js dashboard.js devices.js events.js health.js '
    'investigation.js navigation.js rules.js security.css theme.js').split()]
PUBLIC = RUNTIME + ('.gitattributes .gitignore .githooks/pre-commit .github/workflows/check.yml '
    'README.md README.en.md SECURITY.md LICENSE docs/architecture.md docs/operations.md '
    'docs/pulso.png docs/matrix.png docs/cyberpunk.png demo.py install.py distribution.py '
    'sentinel-smart.timer sentinel-smart.service sentinel-activity.service sentinel-ssh.service '
    'hub.env.example').split()
PUBLIC += ['test_'+name+'.py' for name in (
    'access activity behavior center correlation health incidents investigation '
    'maintenance phase presence release sentinel upgrade').split()]


def copy_files(destination, names):
    destination.mkdir(mode=0o700)
    for name in names:
        src = ROOT/name
        if not src.is_file() or src.resolve()!=src or src.is_symlink():
            raise ValueError('Missing or redirected release entry: '+name)
        dst = destination/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        if src.suffix=='.png':
            shutil.copyfile(src,dst)
        else:
            text = src.read_text(encoding='utf-8-sig')
            normalized = '\n'.join(line.rstrip() for line in text.splitlines()).rstrip()
            dst.write_bytes((normalized+'\n' if normalized else '').encode('utf8'))
        dst.chmod(0o755 if name=='.githooks/pre-commit' else 0o644)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('destination',type=Path)
    copy_files(parser.parse_args().destination,PUBLIC)
