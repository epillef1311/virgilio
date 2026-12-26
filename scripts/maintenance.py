"""Offline operations for the Hub owner. No HTTP routes or third-party imports."""
import argparse
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time

ROOT = Path.home()/'.local/state'
LIVE = ROOT/'sentinel-home'
ARCHIVE = ROOT/'sentinel-backups'
NAME = re.compile(r'sentinel-([0-9]{8})-([0-9a-f]{64})\.db')
TABLES = {'state','events','devices','presence','activity','audit_log','rules',
          'signals','incidents','incident_log','automatic_cases'}


def private(path, directory=False):
    if path.is_symlink() or not (path.is_dir() if directory else path.is_file()):
        raise ValueError('Expected a regular private path')
    info = path.stat()
    if os.name=='posix' and (info.st_uid!=os.getuid() or info.st_mode & 0o077):
        raise ValueError('Check owner and private permissions')


def readonly(path, immutable=False):
    options = '?mode=ro' + ('&immutable=1' if immutable else '')
    db = sqlite3.connect(path.resolve().as_uri()+options,uri=True,timeout=5)
    db.execute('PRAGMA trusted_schema=OFF')
    return db


def check_db(path):
    with closing(readonly(path,True)) as db:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if (db.execute('PRAGMA user_version').fetchone()!=(5,)
                or not TABLES.issubset(tables)
                or db.execute("SELECT 1 FROM sqlite_master WHERE type IN ('trigger','view')").fetchone()
                or db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]
                or db.execute('PRAGMA foreign_key_check').fetchone()):
            raise ValueError('Invalid snapshot or incompatible schema')


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):
            value.update(block)
    return value.hexdigest()


def verify(path):
    match = NAME.fullmatch(path.name)
    if not match:
        raise ValueError('Not a managed backup')
    private(path)
    if digest(path)!=match[2]:
        raise ValueError('Backup checksum mismatch')
    check_db(path)


def copies(folder):
    return sorted((p for p in folder.iterdir() if NAME.fullmatch(p.name)
                   and not p.is_symlink() and p.is_file()),reverse=True)


def sync_directory(path):
    if os.name=='posix':
        fd = os.open(path,os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def backup(source, folder, now):
    if source.parent.is_symlink() or source.is_symlink() or not source.is_file():
        raise ValueError('Missing database')
    folder.mkdir(mode=0o700,exist_ok=True)
    private(folder,True)
    day = datetime.fromtimestamp(now,timezone.utc).strftime('%Y%m%d')
    if any(NAME.fullmatch(p.name)[1]>day for p in copies(folder)):
        raise ValueError('Check system clock before rotation')
    with tempfile.TemporaryDirectory(dir=folder,prefix='.partial-') as tmp:
        stage = Path(tmp)/'events.db'
        with closing(readonly(source)) as db, closing(sqlite3.connect(stage)) as dest:
            db.backup(dest,pages=128,sleep=0.1)
            dest.execute('PRAGMA journal_mode=DELETE')
        stage.chmod(0o600)
        check_db(stage)
        saved = folder/f'sentinel-{day}-{digest(stage)}.db'
        with stage.open('r+b') as stream:
            os.fsync(stream.fileno())
        stage.replace(saved)
        sync_directory(folder)
    verify(saved)
    # Rotate only files generated here. Never traverse arbitrary directories.
    kept = {day}
    for path in copies(folder):
        if path==saved:
            continue
        stamp = NAME.fullmatch(path.name)[1]
        if stamp in kept or len(kept)>=7:
            path.unlink()
        else:
            kept.add(stamp)
    sync_directory(folder)
    return saved


def restore(saved, target):
    verify(saved)
    if target.exists() or target.is_symlink():
        raise FileExistsError
    with tempfile.TemporaryDirectory(dir=target.parent,prefix='.restore-') as tmp:
        stage = Path(tmp)/'ready'
        stage.mkdir(mode=0o700)
        path = stage/'events.db'
        shutil.copyfile(saved,path)
        path.chmod(0o600)
        if digest(path)!=NAME.fullmatch(saved.name)[2]:
            raise ValueError('Backup changed while restoring')
        check_db(path)
        with path.open('r+b') as stream:
            os.fsync(stream.fileno())
        sync_directory(stage)
        stage.rename(target)
        sync_directory(target.parent)


def switch(live, saved, stop, start, healthy):
    """Prepare before stopping. Preserve the old directory for manual rollback."""
    private(live,True)
    verify(saved)
    work = Path(tempfile.mkdtemp(dir=live.parent,prefix='recovery-'))
    previous = work/'previous'
    ready = work/'ready'
    restore(saved,ready)
    stop()
    try:
        live.rename(previous)
        sync_directory(work)
        ready.rename(live)
        sync_directory(live.parent)
        start()
        if not healthy():
            raise RuntimeError('No fresh collection')
    except BaseException:
        if previous.exists():
            if live.exists():
                stop()
                live.rename(work/'failed')
            previous.rename(live)
            sync_directory(live.parent)
        start()
        raise
    return previous


def service(action):
    subprocess.run(['/usr/bin/systemctl','--user',action,'imac-hub.service'],
                   check=True,timeout=90)


def recover(saved):
    service('is-active')
    def healthy():
        # Require cycles newer than the snapshot, including same-second recovery.
        since = int(time.time())+1
        for _ in range(45):
            time.sleep(2)
            try:
                with closing(readonly(LIVE/'events.db')) as db:
                    rows = db.execute("SELECT count(*) FROM state WHERE key GLOB 'health:*' AND seen BETWEEN ? AND ?",
                                      (since,int(time.time()))).fetchone()[0]
                if rows>=2:
                    service('is-active')
                    return True
            except sqlite3.Error:
                continue
        return False
    return switch(LIVE,saved,lambda:service('stop'),lambda:service('start'),healthy)


@contextmanager
def exclusive():
    import fcntl
    fd = os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def preflight(config, live):
    private(config,True)
    for name in ('hub.env','accounts.json','key.pem','cert.pem'):
        private(config/name)
    if live.exists() or live.is_symlink():
        private(live,True)
        db = live/'events.db'
        if db.exists() or db.is_symlink():
            private(db)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='action',required=True)
    commands.add_parser('preflight')
    commands.add_parser('backup')
    commands.add_parser('list')
    for name in ('verify','restore','recover'):
        cmd = commands.add_parser(name)
        cmd.add_argument('snapshot',type=Path)
        if name=='restore':
            cmd.add_argument('destination',type=Path)
        if name=='recover':
            cmd.add_argument('--stop-hub',required=True,action='store_true')
    args = parser.parse_args()
    if args.action=='preflight':
        preflight(Path.home()/'.config/imac-hub',LIVE)
    elif args.action=='backup':
        with exclusive():
            backup(LIVE/'events.db',ARCHIVE,time.time())
        print('Backup verificado.')
    elif args.action=='list':
        private(ARCHIVE,True)
        for path in copies(ARCHIVE):
            print(path)
    elif args.action=='verify':
        verify(args.snapshot)
        print('Cópia verificada.')
    elif args.action=='restore':
        restore(args.snapshot,args.destination)
        print('Restauração preparada.')
    else:
        with exclusive():
            previous = recover(args.snapshot)
        print('Estado anterior em',previous)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,RuntimeError,sqlite3.Error,subprocess.SubprocessError) as error:
        raise SystemExit('Operação não concluída. Verifique o serviço, os arquivos e as permissões. '+type(error).__name__) from None
