import json
import http.client
import threading
from unittest.mock import patch
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing

from virgilio import storage, monitor


class Configuration(unittest.TestCase):
    def load(self, **settings):
        env = {k: v for k, v in os.environ.items() if not k.startswith('HUB_')}
        return subprocess.run([sys.executable, '-I', '-B', '-c',
            "import runpy; s=runpy.run_path('src/server.py'); "
            "print(s['HOST'], s['LAN'], s['INTERFACE'], s['SHARES'].decode())"],
            cwd=Path(__file__).resolve().parents[1], env={**env, **settings}, capture_output=True, text=True)

    def test_defaults_and_example(self):
        self.assertEqual(self.load().stdout.strip(), '127.0.0.1 127.0.0.1/32 eth0 []')
        example = (Path(__file__).resolve().parents[1]/'config/hub.env.example').read_text()
        config = dict(line.split('=', 1) for line in example.splitlines())
        config.update(HUB_SHARES='A:Exemplo',HUB_HOST='192.0.2.2', HUB_LAN='192.0.2.0/24', HUB_INTERFACE='test0')
        self.assertEqual(self.load(**config).stdout.strip(),
                         '192.0.2.2 192.0.2.0/24 test0 [["A", "Exemplo"]]')

    def test_tls_required_on_lan(self):
        import runpy
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,
                HUB_HOST='192.0.2.2',HUB_LAN='192.0.2.0/24',HUB_TLS='0'):
            server = runpy.run_path(str(Path(__file__).resolve().parents[1]/'src/server.py'))
            self.assertTrue(server['require_tls'](Path(tmp)))

    def test_invalid_configuration(self):
        for config in [dict(HUB_HOST='192.0.2.2'), dict(HUB_INTERFACE='../bad'),
                       dict(HUB_SHARES='invalid'), dict(HUB_LAN='0.0.0.0/0')]:
            with self.subTest(config=config):
                self.assertNotEqual(self.load(**config).returncode, 0)


class Upgrade(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.inventory = self.root / 'known_devices.json'
        self.mac = '02:00:00:00:00:ab'
        self.device = dict(mac=self.mac.upper(), name='Exemplo')
        self.inventory.write_text(json.dumps(dict(devices=[self.device])))
        self.db = sqlite3.connect(self.root / 'events.db')
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE state(key TEXT PRIMARY KEY,value TEXT,seen INTEGER);
            INSERT INTO state VALUES('cpu','False',80);
            CREATE TABLE events(ts INTEGER,level TEXT,message TEXT);
            CREATE INDEX by_time ON events(ts);
            INSERT INTO events VALUES(80,'Info','A'),(80,'Info','B');
        """)

    def test_restart_summary_and_restore(self):
        backup = storage.upgrade(self.db, self.root)
        original = self.inventory.read_bytes()
        self.inventory.write_text('{"devices":[]}')
        self.db.close()
        with closing(sqlite3.connect(self.root / 'events.db')) as db:
            self.assertIsNone(storage.upgrade(db, self.root))
            self.assertEqual(db.execute('SELECT mac,name FROM devices').fetchall(),
                             [(self.mac, 'Exemplo')])
            self.assertEqual(db.execute('SELECT value FROM state').fetchone(), ('False',))
            summary = monitor.collect(db, 100, {}, {self.mac}, storage.known(db), [], None)
            self.assertEqual(summary['unknown'], 0)
            self.assertEqual(summary['events'], [(80,'Info','B'), (80,'Info','A')])
            self.assertNotIn(self.mac, str(summary))
        restored = self.root / 'restored'
        storage.restore(backup, restored)
        with closing(sqlite3.connect(restored / 'events.db')) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone(), (0,))
            self.assertEqual(db.execute('SELECT * FROM events ORDER BY rowid').fetchall(),
                             [(80,'Info','A'), (80,'Info','B')])
        self.assertEqual((restored / self.inventory.name).read_bytes(), original)
        with self.assertRaises(FileExistsError):
            storage.restore(backup, restored)

    def test_conflicting_inventory_preserves_database(self):
        self.inventory.write_text(json.dumps(dict(devices=[self.device, dict(mac=self.mac)])))
        with self.assertRaises(ValueError):
            storage.upgrade(self.db, self.root)
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone(), (2,))
        self.assertEqual(self.db.execute('PRAGMA user_version').fetchone(), (0,))

    def test_future_schema(self):
        self.db.execute('PRAGMA user_version=99')
        with self.assertRaises(ValueError):
            storage.upgrade(self.db, self.root)

    def test_rollback_during_copy(self):
        self.db.execute('INSERT INTO events VALUES(81,NULL,NULL)')
        self.db.commit()
        with self.assertRaises(sqlite3.IntegrityError):
            storage.upgrade(self.db, self.root)
        self.assertEqual(self.db.execute('PRAGMA user_version').fetchone(), (0,))
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone(), (3,))
        self.assertEqual(self.db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall(),
                         [('events',), ('state',)])

    def test_http_after_upgrade(self):
        with patch.dict(os.environ, {'HUB_HOST':'127.0.0.1','HUB_LAN':'127.0.0.1/32',
                                     'HUB_INTERFACE':'test0','HUB_SHARES':'A:Exemplo'}):
            import server
        storage.upgrade(self.db, self.root)
        summary = monitor.collect(self.db, 100, {}, {self.mac}, storage.known(self.db), [], None)
        with (
            server.Local(('127.0.0.1', 0), server.Handler) as httpd,
            patch.object(server, 'PORT', httpd.server_port),
            patch.object(server, 'data', b'{"services":[true,true,true]}'),
            patch.object(server, 'security', (0, b'{}')),
        ):
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            def request(path):
                with closing(http.client.HTTPConnection(*httpd.server_address, timeout=3)) as conn:
                    conn.request('GET', path)
                    response = conn.getresponse()
                    self.assertEqual(response.status, 200)
                    return json.loads(response.read())
            try:
                self.assertEqual(request('/sentinel'), {})
                server.publish(summary)
                result = request('/sentinel')
                self.assertEqual(result['events'][0], [80, 'Info', 'Evento informativo'])
                self.assertNotIn(self.mac, str(result).lower())
                self.assertNotIn('Exemplo', str(result))
                self.assertEqual(request('/status')['services'], [True]*3)
                self.assertEqual(request('/shares'), [['A','Exemplo']])
            finally:
                httpd.shutdown()
                thread.join()
