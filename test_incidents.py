import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from sentinel import incidents, storage, monitor, api


class CaseTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)
        with self.db:
            for msg in ('A', 'B'):
                storage.change(self.db, 100, 'ssh:'+msg, '1', msg, initial=True)
        self.create = dict(action='open', event=1, ts=100, title='Teste', severity='Alta')

    def update(self, action, revision, **kwargs):
        return incidents.write(self.db, dict(action=action, id=1, revision=revision, **kwargs), 'demo')

    def test_navigation_summary_and_search(self):
        incidents.write(self.db, self.create, 'demo')
        summary = api.overview(self.db, 200)
        self.assertEqual(summary['states'], {'open': 1})
        self.assertEqual(sum(summary['levels'].values()), 2)
        self.assertEqual(summary['recent'][0]['id'], 1)
        self.assertEqual(api.overview(self.db, 10**9)['levels'], {})
        self.assertEqual(len(api.history(self.db, {'text': 'a'})['rows']), 1)
        self.assertFalse(api.history(self.db, {'text': '%'})['rows'])
        self.assertTrue(incidents.listing(self.db, text='INC-00001', severity='Alta')['rows'])
        self.assertFalse(incidents.listing(self.db, origin='automatic')['rows'])
        self.assertFalse(incidents.listing(self.db, severity='Baixa')['rows'])

    def test_lifecycle(self):
        db = self.db
        incidents.write(db, self.create, 'demo')
        self.update('investigate', 1)
        self.update('attach', 2, event=2, ts=100)
        self.update('note', 3, note='Evidência privada')
        with db:
            summary = monitor.collect(db, 32*86400, {}, {}, set(), [], None)
        self.assertNotIn('privada', str(summary))
        self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0], 0)
        case = self.update('resolve', 4, note='Corrigido')
        self.assertEqual(case['status'], 'resolve')
        self.assertEqual([x['message'] for x in case['timeline'] if x['event']], ['A','B'])
        self.assertTrue(all(x['actor']=='demo' for x in case['timeline']))
        with self.assertRaises(ValueError):
            self.update('note', 5, note='depois')
        incidents.expire(db,case['updated']+31*86400)
        self.assertFalse(incidents.listing(db)['rows'])
        self.assertEqual(db.execute('SELECT count(*) FROM incident_log').fetchone()[0],0)

    def test_protections(self):
        db = self.db
        with self.assertRaises(ValueError):
            incidents.write(db,dict(self.create,ts=101),'demo')
        incidents.write(db,self.create,'demo')
        with self.assertRaises(FileExistsError):
            incidents.write(db,self.create,'demo')
        with self.assertRaises(FileExistsError):
            self.update('note',0,note='obsoleto')
        with self.assertRaises(ValueError):
            self.update('dismiss',1,note=' ')
        self.update('dismiss',1,note='Atividade autorizada')
        self.assertEqual(len(incidents.listing(db)['rows']),1)
        self.assertFalse(incidents.listing(db,'open')['rows'])

    def test_device_and_paging(self):
        db = self.db
        mac = '02:00:00:00:00:01'
        with db:
            monitor.collect(db,101,{}, {mac:{'192.0.2.3'}},set(),[],None)
            for i in range(26):
                storage.change(db,102,str(i),'1','Exemplo',initial=True)
        result = incidents.write(db,dict(self.create,event=3,ts=101),'demo')
        self.assertEqual(result['timeline'][0]['mac'],mac)
        for i in range(26):
            incidents.write(db,dict(self.create,event=i+4,ts=102),'demo')
        first=incidents.listing(db)
        second=incidents.listing(db,before=first['next'])
        self.assertEqual(len(first['rows']),25)
        self.assertEqual([row['id'] for row in second['rows']],[2,1])

    def test_invalid_and_terminal_actions(self):
        db = self.db
        for change in [dict(title=' '),dict(severity='invalid'),dict(note='x'*1001)]:
            with self.assertRaises(ValueError):
                incidents.write(db,dict(self.create,**change),'demo')
        incidents.write(db,self.create,'demo')
        self.update('investigate',1)
        with self.assertRaises(ValueError):
            self.update('investigate',2)
        self.update('dismiss',2,note='Teste autorizado')
        with self.assertRaises(ValueError):
            self.update('attach',3,event=2,ts=100)
        self.assertEqual(incidents.detail(db,1)['revision'],3)

    def test_v3_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with closing(sqlite3.connect(root/'events.db')) as db:
                db.executescript("CREATE TABLE events(message TEXT); INSERT INTO events VALUES('antigo'); PRAGMA user_version=3;")
                backup=storage.upgrade(db,root)
                self.assertIsNone(storage.upgrade(db,root))
                self.assertEqual(db.execute('PRAGMA user_version').fetchone(),(5,))
                self.assertEqual(db.execute('SELECT * FROM events').fetchone(),('antigo',))
                storage.restore(backup,root/'restored')
            with closing(sqlite3.connect(root/'restored/events.db')) as old:
                self.assertEqual(old.execute('PRAGMA user_version').fetchone(),(3,))
