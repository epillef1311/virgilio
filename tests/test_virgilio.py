import ipaddress
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from virgilio import monitor, sources, storage


class VirgilioTests(unittest.TestCase):
    def test_frontend_assets_monitored(self):
        import re
        from virgilio.runtime import FILES
        root = Path(__file__).resolve().parents[1]/'frontend'
        page = (root/'pages/security.html').read_text(encoding='utf8')
        assets = {root/('styles' if path.endswith('.css') else 'scripts')/Path(path).name for path in re.findall(r'(?:src|href)="/(ui/[^"]+)"', page)}
        self.assertEqual(assets, {p for p in FILES if p.parent in (root/'scripts',root/'styles')})
        self.assertTrue(assets and all(p.is_file() for p in assets))

    def test_isolated_entry_point(self):
        subprocess.run([sys.executable, '-I', '-B', '-c',
                        "import runpy; run = runpy.run_path('src/bootstrap.py')['run']; "
                        "assert callable(run); "
                        "assert all(p.is_file() for p in run.__globals__['FILES'][:8])"],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)
        self.mac = '02:00:00:00:00:01'

    def test_passive_filter(self):
        rows = ('Header\n192.0.2.3 1 2 02:00:00:00:00:01 * test0\n'
                '192.0.2.4 1 0 02:00:00:00:00:02 * test0\n'
                '198.51.100.4 1 2 02:00:00:00:00:03 * test0')
        self.assertEqual(sources.neighbors(rows, ipaddress.ip_network('192.0.2.0/24'), 'test0'),
                         {self.mac: {'192.0.2.3'}})

    def test_inventory_and_integrity(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'inventory'
            def check():
                return monitor.collect(self.db, 100, {}, {self.mac}, sources.inventory(path), [path], None)
            self.assertEqual(check()['unknown'], 1)
            self.assertEqual(len(check()['events']), 1)
            path.write_text('{"devices":[{"mac":"02:00:00:00:00:01"}]}')
            self.assertEqual(check()['unknown'], 0)
            self.assertEqual(len(check()['events']), 3)
            self.assertNotIn(self.mac, str(check()))

    def test_thresholds_recovery_and_expiry(self):
        def check(t, online, temp, ssh):
            return monitor.collect(self.db, t, dict(services=[online], temp=temp), set(), set(), [], ssh)['events']
        self.assertFalse(check(1, True, 84, 4))
        self.assertEqual(len(check(2, False, 85, 5)), 3)
        self.assertEqual(len(check(3, False, 85, None)), 3)
        self.assertEqual(len(check(4, True, 80, 0)), 6)
        self.assertFalse(check(31*86400, True, 80, 0))
