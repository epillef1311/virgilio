"""SQLite schema and state transitions."""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import tempfile

from .sources import inventory_records
from . import presence, incidents, correlation


def snapshot(db, inventory, target):
    with closing(sqlite3.connect(target / 'events.db')) as dest:
        db.backup(dest)
        if dest.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('Invalid database backup')
    if inventory.exists():
        shutil.copyfile(inventory, target / inventory.name)


def restore(backup, target):
    """Restore into a new directory only, never over live data."""
    if not (backup / 'complete').is_file():
        raise ValueError('Incomplete backup')
    source = (backup / 'events.db').resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(source, uri=True)) as db:
        target.mkdir(mode=0o700)
        snapshot(db, backup / 'known_devices.json', target)


def known(db):
    return {row[0] for row in db.execute('SELECT mac FROM devices WHERE trusted=1')}


def create_audit(db):
    db.execute("""CREATE TABLE IF NOT EXISTS audit_log (
        ts INTEGER, actor TEXT, mac TEXT, name TEXT, trusted INTEGER, revision INTEGER,
        PRIMARY KEY(mac,revision))""")


def upgrade(db, root):
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if version == 5:
        return None
    if version not in (0,2,3,4) or db.in_transaction:
        raise ValueError('Unsupported schema or pending transaction')
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if version==0 and tables and tables != {'events', 'state'}:
        raise ValueError('Unexpected legacy schema')
    backup = None
    devices = {}
    if root is not None:
        inventory = root / 'known_devices.json'
        if tables or inventory.exists():
            if version==0:
                inventory_records(inventory)
            backup = Path(tempfile.mkdtemp(prefix=f'backup-v0{version or 1}-', dir=root))
            snapshot(db, inventory, backup)
            if version==0:
                devices = inventory_records(backup / inventory.name)
            (backup / 'complete').touch()
    with db:
        db.execute('BEGIN IMMEDIATE')
        correlation.schema(db)
        db.execute('PRAGMA user_version=5')
        if version==4:
            return backup
        incidents.schema(db)
        if version==3:
            return backup
        presence.schema(db)
        if version==2:
            return backup
        db.execute('CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT, seen INTEGER)')
        db.execute("""CREATE TABLE devices (
            id INTEGER PRIMARY KEY, mac TEXT UNIQUE NOT NULL COLLATE NOCASE,
            name TEXT NOT NULL, trusted INTEGER NOT NULL CHECK(trusted IN (0,1)),
            revision INTEGER NOT NULL DEFAULT 1)""")
        db.executemany('INSERT INTO devices(mac,name,trusted) VALUES(?,?,1)', devices.items())
        if tables:
            db.execute('ALTER TABLE events RENAME TO legacy_events')
        db.execute("""CREATE TABLE events (
            id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, level TEXT NOT NULL,
            message TEXT NOT NULL, code TEXT NOT NULL, device_id INTEGER REFERENCES devices(id))""")
        if tables:
            db.execute("""INSERT INTO events(id,ts,level,message,code)
                SELECT rowid,ts,level,message,'legacy' FROM legacy_events""")
            db.execute('DROP TABLE legacy_events')
        db.execute('CREATE INDEX by_time ON events(ts,id)')
        create_audit(db)
    return backup


def initialize(db):
    if db.execute('PRAGMA database_list').fetchone()[2]:
        raise ValueError('Use upgrade with the state directory for persistent databases')
    upgrade(db, None)


def change(db, now, key, value, message, level='Atenção', initial=False):
    event = None
    old = db.execute('SELECT value FROM state WHERE key=?', (key,)).fetchone()
    if (old and old[0] != value) or (not old and initial):
        code = key.split(':', 1)[0]
        mac = key[4:] if code=='mac' else None
        event = db.execute("""INSERT INTO events(ts,level,message,code,device_id)
                      VALUES (?,?,?,?,(SELECT id FROM devices WHERE mac=?))""",
                   (now, level, message, code, mac)).lastrowid
    db.execute('INSERT OR REPLACE INTO state VALUES (?,?,?)', (key, value, now))
    return event
