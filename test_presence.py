import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sentinel import presence, storage


class PresenceTests(unittest.TestCase):
    mac = '02:00:00:00:00:01'
    ip = '192.0.2.1'

    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)

    def cycle(self, now, active=True, ip=None):
        devices = {self.mac:{ip or self.ip}}
        evidence = None if active is None else {(self.mac,ip or self.ip)} if active else set()
        presence.record(self.db, now, devices, evidence)

    def test_transition_and_addresses(self):
        self.cycle(100)
        for t in range(130,401,30):
            self.cycle(t,False)
        self.assertEqual(presence.statuses(self.db,400)[self.mac]['state'],'quiet')
        self.cycle(430,True,'192.0.2.2')
        self.cycle(460,True,'192.0.2.2')
        rows=presence.history(self.db,self.mac)['rows']
        self.assertEqual([r[2] for r in rows],['return','ip','quiet','first'])
        self.assertEqual(rows[1][3],'192.0.2.2')
        self.assertEqual(presence.statuses(self.db,561)[self.mac]['state'],'unavailable')

    def test_missing_data(self):
        self.cycle(100,False)
        self.assertEqual(presence.statuses(self.db,100)[self.mac]['state'],'unknown')
        self.cycle(130)
        self.cycle(160,None)
        self.cycle(700,False)
        self.assertEqual(presence.statuses(self.db,700)[self.mac]['state'],'unknown')
        self.assertEqual([row[2] for row in presence.history(self.db,self.mac)['rows']],
                         ['first','observed'])
        presence.record(self.db,31*86400,{},set())
        self.assertFalse(presence.history(self.db,self.mac)['rows'])

    @patch('sentinel.presence.subprocess.check_output')
    def test_neighbor_evidence(self, command):
        command.return_value=b'[{"state":["STALE"]}]'
        self.assertEqual(presence.reachable('test0'),set())
        command.return_value=json.dumps([dict(state=['REACHABLE'],lladdr=self.mac,dst=self.ip)]).encode()
        self.assertEqual(presence.reachable('test0'),{(self.mac,self.ip)})
        command.side_effect=FileNotFoundError
        self.assertIsNone(presence.reachable('test0'))

    def test_paging(self):
        for i in range(30):
            self.cycle(100+i,ip='192.0.2.'+str(i+1))
        first=presence.history(self.db,self.mac)
        second=presence.history(self.db,self.mac,first['next'])
        self.assertEqual(len(first['rows']),25)
        self.assertEqual(len(second['rows']),5)
        self.assertLess(second['rows'][0][0],first['rows'][-1][0])

    def test_v2_upgrade(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            db=sqlite3.connect(root/'events.db')
            try:
                db.executescript('CREATE TABLE events(message TEXT); INSERT INTO events VALUES("old"); PRAGMA user_version=2;')
                backup=storage.upgrade(db,root)
                self.assertIsNone(storage.upgrade(db,root))
                self.assertEqual(db.execute('SELECT message FROM events').fetchone(),('old',))
                storage.restore(backup,root/'copy')
                with sqlite3.connect(root/'copy/events.db') as restored:
                    self.assertEqual(restored.execute('PRAGMA user_version').fetchone(),(2,))
                restored.close()
            finally:
                db.close()
