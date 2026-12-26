import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import maintenance as ops
from virgilio import monitor, storage

DAY = 86400
NOW = 1700000000


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.live = self.root/'sentinel-home'
        self.live.mkdir(mode=0o700)
        self.source = self.live/'events.db'
        self.folder = self.root/'sentinel-backups'
        with closing(sqlite3.connect(self.source)) as db:
            storage.upgrade(db,self.live)
            db.execute("INSERT INTO state VALUES('pattern:latest','{}',?)",(NOW,))
            db.commit()

    def backup(self, day=0):
        return ops.backup(self.source,self.folder,NOW+day*DAY)

    def test_rotation_and_restore(self):
        first = self.backup()
        other = self.folder/'manual.db'
        other.write_bytes(b'demo')
        for i in range(1,9):
            saved = self.backup(i)
        self.backup(8)
        self.assertEqual(len(ops.copies(self.folder)),7)
        self.assertFalse(first.exists())
        self.assertTrue(other.exists())
        target = self.root/'trial'
        ops.restore(saved,target)
        with closing(sqlite3.connect(target/'events.db')) as db:
            self.assertEqual(db.execute("SELECT seen FROM state WHERE key='pattern:latest'").fetchone(),(NOW,))
        with self.assertRaises(FileExistsError):
            ops.restore(saved,self.live)

    def test_corrupt_or_incomplete(self):
        saved = self.backup()
        saved.write_bytes(b'bad')
        target = self.root/'trial'
        with self.assertRaises(ValueError):
            ops.restore(saved,target)
        self.assertFalse(target.exists())
        with self.assertRaises(ValueError):
            ops.verify(self.source)

    def test_failure_keeps_previous(self):
        saved = self.backup()
        with patch.object(ops,'check_db',side_effect=ValueError):
            with self.assertRaises(ValueError):
                self.backup(1)
        self.assertEqual(ops.copies(self.folder),[saved])
        ops.verify(saved)
        self.assertEqual(list(self.folder.iterdir()),[saved])

    def test_rollback(self):
        saved = self.backup()
        marker = self.live/'original'
        marker.touch()
        with self.assertRaises(RuntimeError):
            ops.switch(self.live,saved,lambda:None,lambda:None,lambda:False)
        self.assertTrue(marker.exists())
        previous = ops.switch(self.live,saved,lambda:None,lambda:None,lambda:True)
        self.assertTrue((previous/'original').exists())
        self.assertFalse(marker.exists())

    def test_failed_recovery_restarts_previous_service(self):
        saved = self.backup()
        marker = self.live/'previous-marker'
        marker.touch()
        calls = []
        with patch.object(ops,'LIVE',self.live), patch.object(ops,'service',side_effect=calls.append), \
             patch.object(ops.time,'sleep'):
            with self.assertRaises(RuntimeError):
                ops.recover(saved)
        self.assertEqual(calls,['is-active','stop','start','stop','start'])
        self.assertTrue(marker.exists())

    def test_wrong_clock_does_not_rotate(self):
        saved = self.backup(3)
        with self.assertRaises(ValueError):
            self.backup(1)
        self.assertEqual(ops.copies(self.folder),[saved])

    def test_failed_start_restores_previous(self):
        saved = self.backup()
        marker = self.live/'previous-marker'
        marker.touch()
        from unittest.mock import Mock
        start = Mock(side_effect=[RuntimeError(),None])
        with self.assertRaises(RuntimeError):
            ops.switch(self.live,saved,lambda:None,start,lambda:True)
        self.assertEqual(start.call_count,2)
        self.assertTrue(marker.exists())

    def test_preflight(self):
        config = self.root/'config'
        config.mkdir(mode=0o700)
        self.source.chmod(0o600)
        for name in ('hub.env','accounts.json','key.pem','cert.pem'):
            (config/name).touch(mode=0o600)
        ops.preflight(config,self.live)
        (config/'key.pem').unlink()
        with self.assertRaises(ValueError):
            ops.preflight(config,self.live)

    @unittest.skipUnless(os.name=='posix','Debian permissions')
    def test_unsafe_permissions_and_links(self):
        saved = self.backup()
        self.assertEqual(saved.stat().st_mode & 0o777,0o600)
        saved.chmod(0o644)
        with self.assertRaises(ValueError):
            ops.verify(saved)
        saved.chmod(0o600)
        alias = self.root/saved.name
        alias.symlink_to(saved)
        with self.assertRaises(ValueError):
            ops.verify(alias)
        self.folder.chmod(0o755)
        with self.assertRaises(ValueError):
            self.backup(1)

    def test_incompatible_database(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.execute('PRAGMA user_version=99')
        with self.assertRaises(ValueError):
            self.backup()
        self.assertFalse(ops.copies(self.folder))

    def test_isolated_cli(self):
        result = subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve().parents[1]/'scripts/maintenance.py'),
                                 'verify',str(self.backup())],capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_audit_cutoff(self):
        with closing(sqlite3.connect(self.source)) as db:
            for i in range(2):
                db.execute("INSERT INTO audit_log VALUES(?,'demo','m','name',1,?)",(NOW-90*DAY-i,i))
            monitor.collect(db,NOW,{}, {},set(),[],0)
            self.assertEqual(db.execute('SELECT count(*) FROM audit_log').fetchone()[0],1)
