import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch

from virgilio import correlation, storage, monitor, incidents


class Rules(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)
        self.macs=['02:00:00:00:00:%02x'%i for i in range(1,6)]

    def collect(self,t,devices=(),failures=None,services=(),files=()):
        with self.db:
            return monitor.collect(self.db,t,dict(services=services),set(devices),
                                   storage.known(self.db),files,failures)

    def cases(self):
        return incidents.listing(self.db)['rows']

    def test_distinct_window_and_followup(self):
        self.collect(1,self.macs[:1])
        self.collect(2,self.macs[:1])
        self.collect(301,self.macs[:3])
        self.assertFalse(self.cases())
        summary=self.collect(302,self.macs[:4])
        self.assertEqual(self.cases()[0]['evidence'],3)
        self.assertNotIn(self.macs[1],str(summary))
        self.collect(303,self.macs)
        self.collect(304,self.macs)
        self.assertEqual(len(self.cases()),1)
        case=incidents.detail(self.db,1)
        self.assertEqual(case['rule'],'network')
        self.assertEqual(len(case['timeline']),4)

    def test_ssh_no_double_count_and_rearm(self):
        for i in range(5):
            self.collect(i,failures=4)
        self.assertFalse(self.cases())
        self.collect(6,failures=5)
        incidents.write(self.db,dict(id=1,action='dismiss',revision=1,note='Teste'),'demo')
        for t,n in [(7,None),(8,6),(9,0),(10,5)]:
            self.collect(t,failures=n)
        self.assertEqual(len(self.cases()),2)

    def test_services_and_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            key=Path(folder)/'authorized_keys'
            self.collect(1,services=[False,True],files=[key])
            self.collect(2,services=[True,True])
            self.collect(3,services=[False,True])
            self.assertFalse(self.cases())
            key.write_text('synthetic')
            self.collect(4,services=[False,False],files=[key])
            self.assertEqual({c['rule'] for c in self.cases()},{'services','keys'})

    def test_config(self):
        config=correlation.rules(self.db)['network']
        with self.assertRaises(ValueError):
            correlation.configure(self.db,'network',dict(config,window=-1),'demo')
        correlation.configure(self.db,'network',dict(config,threshold=1,severity='Alta'),'demo')
        with self.assertRaises(FileExistsError):
            correlation.configure(self.db,'network',config,'demo')
        self.collect(1,self.macs[:1])
        self.assertEqual(self.cases()[0]['severity'],'Alta')

    def test_manual_evidence(self):
        self.collect(100,self.macs[:1])
        incidents.write(self.db,dict(action='open',title='Manual',severity='Baixa',event=1,ts=100),'demo')
        self.collect(101,self.macs[:3])
        self.assertEqual(len(self.cases()),1)

    def test_disabled_and_reconfigured_window(self):
        self.collect(1,self.macs[:2])
        cfg=correlation.rules(self.db)['network']
        cfg=correlation.configure(self.db,'network',dict(cfg,enabled=False),'demo')['network']
        self.collect(2,self.macs[:3])
        correlation.configure(self.db,'network',dict(cfg,enabled=True,threshold=2,window=60),'demo')
        self.collect(3,self.macs[:4])
        self.assertFalse(self.cases())
        self.collect(4,self.macs)
        self.assertEqual(self.cases()[0]['evidence'],2)

    def test_rollback_during_open(self):
        with patch.object(incidents,'append',side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.collect(1,self.macs[:3])
        for table in ['events','signals','incidents','incident_log','automatic_cases']:
            self.assertEqual(self.db.execute('SELECT count(*) FROM '+table).fetchone(),(0,))
        self.collect(2,self.macs[:3])
        self.assertEqual(len(self.cases()),1)

    def test_restart_pending_and_expiry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for t,devices in [(10,self.macs[:2]),(40,self.macs[:3]),(70,self.macs[:3])]:
                with closing(sqlite3.connect(root/'events.db')) as db:
                    storage.upgrade(db,root)
                    with db:
                        monitor.collect(db,t,{},set(devices),set(),[],None)
                    if t==70:
                        self.assertEqual(len(incidents.listing(db)['rows']),1)
                        case=incidents.write(db,dict(id=1,revision=3,action='resolve',note='OK'),'demo')
                        incidents.expire(db,case['updated']+31*86400)
                        self.assertFalse(db.execute('SELECT * FROM automatic_cases').fetchall())

    def test_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with closing(sqlite3.connect(root/'events.db')) as db:
                incidents.schema(db)
                db.execute('PRAGMA user_version=4')
                db.commit()
                backup=storage.upgrade(db,root)
                self.assertIsNone(storage.upgrade(db,root))
                self.assertEqual(db.execute('PRAGMA user_version').fetchone(),(5,))
                storage.restore(backup,root/'restore')
            with closing(sqlite3.connect(root/'restore/events.db')) as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone(),(4,))
