import json
import sqlite3
import unittest
from unittest.mock import patch
from sentinel import incidents

from sentinel import behavior, storage, health, monitor, presence

DAY = 86400
NOW = 20000*DAY
MAC = '02:00:00:00:00:02'


class BehaviorTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)

    def sample(self, ts, cpu=15, used=10):
        health.save(self.db, ts, dict(history=[[cpu]],ram=[1,4]),[dict(label='Sistema',used=used)],None)
        behavior.tick(self.db,ts)
        return behavior.view(self.db,ts)

    def test_learning_and_gap(self):
        for day in range(6):
            self.sample(NOW+day*DAY)
        data = self.sample(NOW+9*DAY,97)
        self.assertEqual(data['metrics']['cpu']['days'],6)
        self.assertIsNone(data['metrics']['cpu']['usual'])
        self.assertFalse(data['alerts'])
        self.assertTrue(behavior.view(self.db,NOW+10*DAY)['stale'])

    def test_outlier_private_once(self):
        for day in range(8):
            self.sample(NOW+day*DAY)
        ts = NOW+8*DAY
        for offset in (0,30,300):
            data = self.sample(ts+offset,95,30)
        self.assertEqual(data['metrics']['cpu']['usual'],15)
        self.assertEqual(len(data['alerts']),2)
        self.assertFalse(data['devices'])
        self.assertFalse(monitor.collect(self.db,ts+300,{}, {}, set(), [], 0)['events'])

    def test_device_learning(self):
        self.db.execute("INSERT INTO devices(mac,name,trusted) VALUES(?, 'Demo',0)",(MAC,))
        for day in range(8):
            ts = NOW+day*DAY
            presence.record(self.db,ts,{MAC:['192.0.2.1']},{(MAC,'192.0.2.1')})
            self.sample(ts)
        ts += DAY+36000
        presence.record(self.db,ts,{MAC:['192.0.2.1']},{(MAC,'192.0.2.1')})
        data = self.sample(ts)
        self.assertEqual(data['devices'][0]['score'],30)
        self.assertEqual(self.db.execute('SELECT trusted FROM devices').fetchone()[0],0)
        self.db.commit()
        with patch('sentinel.incidents.time.time',return_value=ts):
            incidents.write(self.db,dict(action='open',event=data['alerts'][0]['id'],ts=ts,
                            title='Demo',severity='Alta'),'demo')
            incidents.write(self.db,dict(action='dismiss',id=1,revision=1,note='Demo'),'demo')
        self.assertEqual(behavior.view(self.db,ts)['devices'][0]['score'],0)

    def test_independent_authentication_and_retention(self):
        for day in range(8):
            ts=NOW+day*DAY
            count=12 if day==7 else 1
            self.db.execute("INSERT OR REPLACE INTO state VALUES('source:samba',?,?)",
                            (json.dumps(['ok',count]),ts))
            self.db.execute("INSERT INTO state VALUES(?,?,?)",
                            ('bucket:samba:success:'+str(ts-60),str(count),ts-60))
            data=self.sample(ts)
        self.assertTrue(data['metrics']['auth_samba']['high'])
        self.assertIsNone(data['metrics']['auth_jellyfin']['value'])
        self.sample(ts+16*DAY)
        self.assertEqual(self.db.execute("SELECT count(*) FROM state WHERE key GLOB 'pattern:slot:*'").fetchone()[0],1)


    def test_return_after_restart(self):
        self.db.execute("INSERT INTO devices(mac,name,trusted) VALUES(?, 'Demo',0)",(MAC,))
        for day in range(7):
            ts = NOW+day*DAY
            presence.record(self.db,ts,{MAC:['192.0.2.1']},{(MAC,'192.0.2.1')})
            self.sample(ts)
        self.db.commit()
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'events.db'
            disk = sqlite3.connect(path)
            self.db.backup(disk)
            disk.close()
            disk = sqlite3.connect(path)
            try:
                ts += 7*DAY
                presence.record(disk,ts,{MAC:['192.0.2.1']},{(MAC,'192.0.2.1')})
                health.save(disk,ts,{},[],None)
                behavior.tick(disk,ts)
                behavior.tick(disk,ts)
                result = behavior.view(disk,ts)
                self.assertEqual(result['devices'][0]['score'],45)
                self.assertEqual(len(result['alerts']),1)
                presence.record(disk,ts+30,{},None)
                self.assertIsNone(behavior.view(disk,ts+30)['devices'][0]['score'])
            finally:
                disk.close()

    def test_missing_source_not_zero(self):
        self.db.execute("INSERT INTO state VALUES('source:samba',?,?)",(json.dumps(['error',0]),NOW))
        data = self.sample(NOW)
        self.assertIsNone(data['metrics']['samba']['value'])
        self.assertEqual(data['metrics']['samba']['status'],'error')
