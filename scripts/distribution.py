"""Explicit release manifest. Never copy the development tree recursively."""
import argparse
from pathlib import Path
import shutil
import sys

if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from virgilio.layout import ROOT, RUNTIME, UNITS

PUBLIC = RUNTIME + ('.gitattributes .gitignore .githooks/pre-commit .github/workflows/check.yml '
    'README.md README.en.md LICENSE docs/farol.svg docs/architecture.md docs/operations.md '
    'docs/operations.en.md docs/architecture.en.md docs/access.md docs/access.en.md '
    'docs/screenshots/pulso.png docs/screenshots/matrix.png docs/screenshots/cyberpunk.png '
    'demo/demo.py demo/lab.py demo/lab-link.html demo/lab.html demo/lab.js demo/lab.css '
    'scripts/install.py scripts/distribution.py tests/__init__.py '
    'deploy/systemd/sentinel-smart.timer deploy/systemd/sentinel-smart.service '
    'deploy/systemd/sentinel-activity.service deploy/systemd/sentinel-ssh.service '
    'config/hub.env.example').split()
PUBLIC += [f'docs/{guide}{suffix}.md' for guide in (
    'threat-model', 'investigations/ssh-authentication', 'investigations/unknown-device',
    'investigations/file-integrity', 'investigations/unusual-access'
) for suffix in ('', '.en')]
PUBLIC += ['tests/test_'+name+'.py' for name in (
    'access activity behavior center correlation documentation health incidents investigation lab '
    'maintenance phase presence release virgilio upgrade').split()]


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
