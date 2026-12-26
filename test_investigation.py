import sqlite3
import unittest
from unittest.mock import patch

from sentinel import storage, incidents, investigation

NOW = 1700000000
MAC = '02:00:00:00:00:01'
OTHER = '02:00:00:00:00:02'


class InvestigationTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)
        self.db.executemany("INSERT INTO devices(mac,name,trusted) VALUES(?,'Demo',0)",[(MAC,),(OTHER,)])
        self.db.execute("INSERT INTO events VALUES(1,?,'Atenção','Demo','behavior',1)",(NOW,))
        self.db.execute("INSERT INTO events VALUES(2,?,'Info','Global','cpu',NULL)",(NOW,))
        self.db.execute("INSERT INTO activity(mac,ts,kind,ips) VALUES(?,?,'ip','192.0.2.1')",(MAC,NOW))
        self.db.commit()
        with patch('sentinel.incidents.time.time',return_value=NOW):
            incidents.write(self.db,dict(action='open',event=1,ts=NOW,title='Exemplo',severity='Alta'),'demo')
            incidents.write(self.db,dict(action='dismiss',id=1,revision=1,note='privado'),'demo')

    def page(self, **q):
        return investigation.timeline(self.db,q,NOW)

    def test_evidence_and_decisions(self):
        rows = self.page(mac=MAC)['rows']
        self.assertEqual(len(rows),4)
        self.assertEqual(rows[0]['action'],'dismiss')
        self.assertNotIn('privado',str(rows))
        self.assertFalse(self.page(mac=OTHER)['rows'])
        self.assertEqual(self.page(kind='alert')['rows'][0]['case_id'],1)
        self.assertEqual(len(self.page()['rows']),5)

    def test_profile(self):
        result = investigation.profile(self.db,MAC,NOW)
        self.assertEqual(result['cases'][0]['status'],'dismiss')
        self.assertEqual(result['addresses'],[dict(ts=NOW,ips='192.0.2.1')])
        self.assertFalse(investigation.profile(self.db,OTHER,NOW)['addresses'])
        self.assertIsNone(result['risk']['score'])
        self.assertFalse(investigation.profile(self.db,OTHER,NOW)['cases'])
        with self.assertRaises(ValueError):
            investigation.profile(self.db,'invalid',NOW)

    def test_cursor_ties(self):
        self.db.executemany("INSERT INTO activity(mac,ts,kind) VALUES(?,?,'quiet')",[(MAC,NOW)]*46)
        cursor = ''
        keys = []
        while True:
            page = self.page(before=cursor)
            keys.extend(r['key'] for r in page['rows'])
            cursor = page['next']
            if not cursor:
                break
        self.assertEqual(len(keys),51)
        self.assertEqual(len(set(keys)),51)

    def test_bounds(self):
        for q in [{'kind':'bad'},{'mac':'?'},{'before':'1:2'},{'days':'0'}]:
            with self.assertRaises(ValueError):
                self.page(**q)
        self.db.execute("INSERT INTO events VALUES(3,?,'Info','Old','cpu',NULL)",(NOW-90000,))
        self.assertEqual(len(self.page(days='1')['rows']),5)
        self.assertEqual(len(self.page(days='7')['rows']),6)
