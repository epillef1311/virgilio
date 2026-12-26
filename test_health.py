import json
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sentinel import health, smart, storage


class HealthTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'report.json'
        self.sample = dict(history=[[0, 1, 2]], ram=[3, 8], disk=[4, 12], uptime=123,
                           temp=None, services=[True, False, True])

    def test_history_coverage_and_expiry(self):
        self.assertEqual(health.view(self.db, 100000)['status'], 'empty')
        self.save(96000, self.sample)
        self.save(99000, {})
        self.save(100000, dict(self.sample, services=[False, False, True]))
        page = health.view(self.db, 100002)
        self.assertEqual(page['current']['cpu'], 0)
        self.assertIsNone(page['current']['temp'])
        self.assertEqual(page['current']['ram'], [3, 8])
        self.assertEqual(page['services'][0], dict(up=1, total=2))
        self.assertEqual(page['services'][1], dict(up=0, total=2))
        self.assertEqual(len(page['hours']), 24)
        self.assertIsNone(page['hours'][0]['cpu'])
        self.assertEqual(page['hours'][-1]['ram'], 37.5)
        self.assertEqual(health.view(self.db, 100101)['status'], 'stale')
        self.save(200000, {})
        page = health.view(self.db, 200000)
        self.assertEqual(page['status'], 'error')
        self.assertEqual(page['services'][0]['total'], 0)
        self.assertEqual(self.db.execute("SELECT count(*) FROM state WHERE key GLOB 'health:*'").fetchone()[0], 1)

    def save(self, ts, metrics):
        with self.db:
            health.save(self.db, ts, metrics, [], None)

    def test_smart_privacy(self):
        raw = dict(serial_number='PRIVATE', model_name='Example', smart_status={'passed':True},
                   temperature={'current':39},power_on_time={'hours':42})
        result = smart.parse(raw, 0)
        self.assertEqual(result, {'status':'ok','temp':39,'hours':42})
        self.assertEqual(smart.parse(raw, 8)['status'], 'failed')
        self.assertEqual(smart.parse(raw, 64)['status'], 'warning')
        self.assertEqual(smart.parse({}, 0)['status'], 'unknown')
        self.assertEqual(smart.parse({}, 2)['status'], 'error')
        self.assertEqual(smart.parse({}, 99)['status'], 'standby')
        self.path.write_text(json.dumps(dict(ts=600, disks=[dict(result, serial='PRIVATE')])))
        self.assertNotIn('PRIVATE', str(health.report(self.path, 620)))
        self.assertEqual(health.report(self.path, 620)['disks'][0], result)
        self.assertEqual(health.report(self.path, 1800)['status'], 'stale')
        self.assertEqual(health.report(None, 620)['status'], 'off')
        self.path.write_text('invalid')
        self.assertEqual(health.report(self.path, 620)['status'], 'error')

    def test_isolated_disk_failure(self):
        with patch('subprocess.run', side_effect=subprocess.TimeoutExpired('smartctl', 10)):
            self.assertEqual(smart.probe('/dev/sda')['status'], 'timeout')
        with patch('subprocess.run') as run:
            self.assertEqual(smart.probe('/dev/../private')['status'], 'invalid')
            run.assert_not_called()

    def test_partial_sample_and_recovery(self):
        self.save(300, dict(self.sample, services=[True], history=[]))
        data = health.view(self.db, 301)
        self.assertEqual(data['status'], 'partial')
        self.assertIsNone(data['current']['cpu'])
        self.assertEqual(data['services'][1]['total'], 0)
        self.save(330, self.sample)
        self.assertEqual(health.view(self.db, 331)['status'], 'ok')

    def test_protect_smart_boundary(self):
        self.assertEqual(health.report(self.path, 100)['status'], 'missing')
        for raw in ['x'*9000, '{"ts":110,"disks":[{"status":"ok"}]}',
                    '{"ts":90,"disks":[{"status":"PRIVATE"}]}']:
            self.path.write_text(raw)
            self.assertEqual(health.report(self.path, 100)['status'], 'error')
        self.path.write_text('{"ts":90,"disks":[{"status":"ok","temp":true,"hours":-1}]}')
        with self.db:
            health.save(self.db, 100, self.sample, [], self.path)
        disk = health.view(self.db, 100)['current']['smart']['disks'][0]
        self.assertIsNone(disk['hours'])
        self.assertIsNone(disk['temp'])
        self.assertEqual(health.view(self.db, 1000)['current']['smart']['status'], 'stale')

    def test_volume_deduplication(self):
        from types import SimpleNamespace
        with patch('os.stat',return_value=SimpleNamespace(st_dev=1)), patch(
                'os.statvfs',create=True,return_value=SimpleNamespace(
                    f_frsize=2**30,f_blocks=12,f_bfree=8,f_bavail=7)):
            self.assertEqual(health.volumes(),[dict(label='Sistema',used=4,free=7)])

    def test_probe_does_not_pass_device_metadata(self):
        raw = b'{"smart_status":{"passed":true},"serial_number":"PRIVATE"}'
        with patch('subprocess.run',return_value=subprocess.CompletedProcess([],0,stdout=raw)) as run:
            disk=smart.probe('/dev/sda')
            self.assertEqual(disk['status'],'ok')
            self.assertNotIn('PRIVATE',str(disk))
            self.assertIn('standby,99',run.call_args.args[0])
