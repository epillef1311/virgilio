import sqlite3
import json
import time
from unittest.mock import Mock
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess
from virgilio import storage, monitor, sources, api


class Phase(unittest.TestCase):
    def test_hostname_identity(self):
        from virgilio import hostnames
        from ipaddress import ip_network
        db=self.db
        lookup=hostnames.Resolver(ip_network('192.0.2.0/24'))
        def cycle(t, ip):
            devices={self.mac:{ip}}
            names=lookup.lookup(devices,t)
            summary=monitor.collect(db,t,{},devices,set(),[],None)
            hostnames.save(db,devices,names,t)
            self.assertNotIn('example.local', str(summary))
            return api.devices(db)[0]
        with patch.object(hostnames,'resolve',return_value='example.local') as resolver:
            row=cycle(100,'192.0.2.10')
            self.assertEqual(row['hostname'],'example.local')
            self.assertFalse(row['trusted'])
            self.assertFalse(row['name'])
            cycle(130,'192.0.2.10')
            self.assertEqual(resolver.call_count,1)
        with patch.object(hostnames,'resolve',return_value=None):
            self.assertIsNone(cycle(160,'192.0.2.11')['hostname'])

    def test_hostname_validation(self):
        from virgilio import hostnames
        for name in ['192.0.2.1','bad name','<b>','-bad','x'*64,'localhost']:
            self.assertIsNone(hostnames.clean(name))
        self.assertEqual(hostnames.clean('Example.local.'),'Example.local')

    def test_private_inventory_details(self):
        db = self.db
        with patch('virgilio.api.registry', return_value={'001122':'Example','001122A':'Lab'}):
            self.assertEqual(api.vendor('00:11:22:ab:00:01'),'Lab')
            self.assertIsNone(api.vendor('02:11:22:ab:00:01'))
            self.assertIsNone(api.vendor('00:ab:cd:00:00:01'))
        for t,ip in [(10,'192.0.2.2'), (20,'192.0.2.3')]:
            summary = monitor.collect(db,t,{}, {self.mac:{ip}},set(),[],None)
            self.assertNotIn(ip,str(summary))
        monitor.collect(db,30,{}, {},set(),[],None)
        row = api.devices(db)[0]
        self.assertEqual(row['ips'],['192.0.2.3'])
        self.assertTrue(row['local'])
        self.assertEqual(row['seen'],20)
        monitor.collect(db,31*86400,{}, {},set(),[],None)
        self.assertFalse(db.execute("SELECT 1 FROM state WHERE key LIKE 'ip:%'").fetchall())

    def test_relay(self):
        path = Mock()
        payload = dict(ts=int(time.time()), status='ok', accepted=2, failed=0, extra='private')
        path.read_text.return_value=json.dumps(payload)
        self.assertEqual(sources.ssh_report(path),dict(status='ok',accepted=2,failed=0))
        payload['ts']-=150
        path.read_text.return_value=json.dumps(payload)
        self.assertEqual(sources.ssh_report(path)['status'],'error')
        path.read_text.side_effect=PermissionError()
        self.assertEqual(sources.ssh_report(path)['status'],'denied')

    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)
        self.mac = '02:00:00:00:00:ab'

    def test_register_audit_and_conflict(self):
        db = self.db
        monitor.collect(db, 100, {}, {self.mac}, set(), [], None)
        db.commit()
        row = api.devices(db)[0]
        self.assertEqual(row['seen'], 100)
        self.assertFalse(row['trusted'])
        self.assertEqual(api.history(db,{})['rows'][0][-1],self.mac)
        data = dict(mac=self.mac, name='Teste', trusted=True, revision=row['revision'])
        api.register(db, data, 'admin')
        self.assertIn(self.mac, storage.known(db))
        with self.assertRaises(FileExistsError):
            api.register(db, data, 'admin')
        self.assertEqual(len(api.audit(db, self.mac)), 1)

    def test_pages(self):
        for i in range(31):
            storage.change(self.db, 100, str(i), 'a', 'Teste', 'Info', True)
        storage.change(self.db, 100, 'b', 'b', 'Outro', 'Revisar', True)
        first = api.history(self.db, {'level':'Info'})
        second = api.history(self.db, {'level':'Info','before':first['next']})
        self.assertEqual(len(first['rows'])+len(second['rows']), 31)
        self.assertEqual(sum(n for day,n in second['days']), 31)

    @patch('virgilio.sources.subprocess.run')
    def test_restricted_journal_json_would_be_empty(self, run):
        run.side_effect = [CompletedProcess([],0,b'',b'Hint: You are currently not seeing messages'),
                           CompletedProcess([],0,b'',b'')]
        self.assertEqual(sources.ssh_report()['status'],'denied')
        self.assertEqual(run.call_count,1)

    @patch('virgilio.sources.subprocess.run')
    def test_ssh(self, run):
        for code, err, result in [(0,b'', 'ok'), (1,b'Permission denied','denied'), (1,b'error','error')]:
            run.return_value = CompletedProcess([],code,b'',err)
            self.assertEqual(sources.ssh_report()['status'], result)
        run.return_value = CompletedProcess([],0,b'{"MESSAGE":"Accepted publickey"}\n{"MESSAGE":"Failed password for example"}',b'')
        self.assertEqual(sources.ssh_report(), dict(status='ok',accepted=1,failed=1))
