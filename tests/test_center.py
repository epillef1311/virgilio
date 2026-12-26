import json
import sqlite3
import unittest
from unittest.mock import patch

from virgilio import center, incidents, storage


class CenterTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)
        self.monday = 20003 * 86400  # 2024-10-07 UTC
        self.now = self.monday + 601

    def seed(self):
        private = '=demo.local 192.0.2.1 02:00:00:00:00:01'
        ts = self.monday-60
        storage.change(self.db, ts, 'secret:demo', '1', private, 'Atenção', True)
        self.db.commit()
        with patch('virgilio.incidents.time.time', return_value=ts):
            incidents.write(self.db, dict(action='open',event=1,ts=ts,title=private,severity='Alta'), 'actor-demo')
            incidents.write(self.db, dict(action='resolve',id=1,revision=1,note=private), 'actor-demo')
        storage.change(self.db, self.monday, 'other', '1', 'next day', 'Crítico', True)
        self.db.commit()

    def test_periods_privacy_and_replay(self):
        self.seed()
        center.tick(self.db, self.monday-1)
        center.tick(self.db, self.now)
        first = center.inbox(self.db,'reader',self.now)
        center.tick(self.db, self.now+30)
        self.assertEqual(first, center.inbox(self.db,'reader',self.now+30))
        reports = [r for r in first['reports'] if r['end']==self.monday]
        self.assertEqual({r['days'] for r in reports},{1,7})
        for report in reports:
            values = report['totals']
            self.assertEqual(values['eventos'],1)
            self.assertEqual(values['abertos'],1)
            self.assertEqual(values['resolvidos'],1)
            self.assertTrue(all(type(n) is int for n in values.values()))
            self.assertEqual(report['coverage'],'partial')
        for word in ['demo','192.0.2.1','02:00','secret','next day']:
            self.assertNotIn(word,json.dumps(first))

    def test_read_state_is_personal_and_limited(self):
        self.seed()
        data = center.inbox(self.db,'reader',self.now)
        self.assertEqual(len(data['items']),3)
        key = data['items'][0]['key']
        center.mark(self.db,'reader',{'keys':[key]},self.now)
        self.assertTrue(center.inbox(self.db,'reader',self.now)['items'][0]['read'])
        self.assertFalse(center.inbox(self.db,'admin',self.now)['items'][0]['read'])
        for data in [{'keys':['forged']},{'keys':[key],'user':'admin'},{'keys':[True]}]:
            with self.assertRaises(ValueError):
                center.mark(self.db,'reader',data,self.now)

    def test_empty_and_retention(self):
        center.tick(self.db,self.now)
        self.assertEqual(center.inbox(self.db,'reader',self.now)['reports'],[])
        center.tick(self.db,self.now+86400)
        page=center.inbox(self.db,'reader',self.now+86400)
        self.assertEqual(page['reports'][0]['totals']['eventos'],0)
        center.tick(self.db,self.now+40*86400)
        self.assertFalse(center.inbox(self.db,'reader',self.now+40*86400)['reports'])

    def test_full_day_boundary_and_restart(self):
        for ts in range(self.monday-center.DAY, self.monday, 300):
            center.tick(self.db,ts)
        center.tick(self.db,self.monday+599)
        self.assertFalse(center.inbox(self.db,'admin',self.monday+599)['reports'])
        center.tick(self.db,self.monday+600)
        rows = center.inbox(self.db,'admin',self.now)['reports']
        self.assertEqual({r['days']:r['coverage'] for r in rows},{1:'full',7:'partial'})
        center.tick(self.db,self.now+3*center.DAY)
        catchup = center.inbox(self.db,'admin',self.now+3*center.DAY)['reports']
        self.assertEqual(len(catchup),3)
        self.assertEqual(catchup[0]['coverage'],'partial')

    def test_backfill_without_coverage_and_transaction_retry(self):
        self.seed()
        with self.assertRaises(RuntimeError):
            with self.db:
                center.tick(self.db,self.now)
                raise RuntimeError
        self.assertFalse(center.inbox(self.db,'demo',self.now)['reports'])
        center.tick(self.db,self.now)
        rows = center.inbox(self.db,'demo',self.now)['reports']
        self.assertEqual(len(rows),2)
        self.assertTrue(all(r['coverage']=='unknown' for r in rows))

    def test_bounded_inbox_preserves_concurrent_arrival(self):
        for i in range(70):
            storage.change(self.db,self.now-100+i,str(i),'1','demo','Revisar',True)
        self.db.commit()
        items = center.inbox(self.db,'demo',self.now)['items']
        self.assertEqual(len(items),60)
        keys=[item['key'] for item in items]
        center.mark(self.db,'demo',{'keys':keys},self.now)
        storage.change(self.db,self.now,'last','1','demo','Crítico',True)
        self.db.commit()
        self.assertEqual(sum(not it['read'] for it in center.inbox(self.db,'demo',self.now)['items']),1)
        self.assertFalse(center.inbox(self.db,'demo',self.now+7*center.DAY+1)['items'])
