import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


class PublicTests(unittest.TestCase):
    def test_summary_drops_private_text(self):
        private = '192.0.2.55 demo.example 02:00:00:00:00:01'
        with patch.dict(os.environ,HUB_HOST='127.0.0.1',HUB_LAN='127.0.0.1/32'):
            server = runpy.run_path(str(Path(__file__).resolve().parents[1]/'src/server.py'))
        publish = server['publish']
        publish(dict(ts=101,observed=3,ssh=None,hostname=private,ssh_status=private,
                     events=[(100,'Info',private),(100,private,'test')]))
        result = json.loads(publish.__globals__['security'][1])
        self.assertNotIn(private,str(result))
        self.assertEqual(result['events'],[[100,'Info','Evento informativo']])
        self.assertEqual(result['observed'],3)

    def test_demo_uses_generated_inventory(self):
        from demo import seed
        import sqlite3
        from contextlib import closing
        with tempfile.TemporaryDirectory() as folder:
            with closing(sqlite3.connect(':memory:')) as db:
                seed(db,Path(folder),1700000000)
                rows = db.execute('SELECT mac FROM devices').fetchall()
                self.assertGreater(len(rows),1)
                self.assertTrue(all(m.startswith('02:00:00:00:00:') for m, in rows))
                self.assertTrue(db.execute('SELECT 1 FROM incidents').fetchone())
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(),('ok',))

    def test_farol_in_clean_distribution(self):
        from distribution import PUBLIC, copy_files
        from xml.etree import ElementTree
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'public'
            copy_files(target,PUBLIC)
            mark = ElementTree.parse(target/'docs/farol.svg').find('.//{*}path')
            for page in ('index','security'):
                html = (target/f'frontend/pages/{page}.html').read_text(encoding='utf8')
                self.assertIn(f'<path d="{mark.attrib["d"]}"/></svg>VIRGILIO',html)
            for readme in ('README.md','README.en.md'):
                self.assertIn('docs/farol.svg',(target/readme).read_text(encoding='utf8'))

    def test_runtime_distribution(self):
        from distribution import copy_files, RUNTIME, PUBLIC
        self.assertTrue(set(RUNTIME).issubset(PUBLIC))
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'runtime'
            copy_files(target,RUNTIME)
            for unit in (target/'deploy/systemd').glob('*.service'):
                for line in unit.read_text().splitlines():
                    if line.startswith(('ExecStart=', 'ExecStartPre=')):
                        script = next(part for part in line.split() if part.endswith('.py'))
                        self.assertTrue((target/script).is_file(),script)
            self.assertIn('VIRGILIO',(target/'frontend/pages/security.html').read_text(encoding='utf8'))
            self.assertFalse((target/'tests').exists())

    def test_manifest_rejects_private_paths(self):
        from distribution import PUBLIC
        self.assertEqual(len(PUBLIC),len(set(PUBLIC)))
        for item in PUBLIC:
            self.assertFalse(Path(item).is_absolute())
            self.assertFalse(set(Path(item).parts) & {'private','.superdesign','..','.git'})
            self.assertNotIn(item,{'AGENTS.md','PRIVACIDADE.md','SENTINEL.md','ARQUITETURA.md','WORKFLOW.md'})
            self.assertNotIn(Path(item).suffix,{'.db','.csv','.env','.json','.pem','.key','.zip','.log'})

    @unittest.skipUnless(os.name=='posix','Debian only')
    def test_first_install(self):
        import secrets
        from install import install
        from maintenance import preflight
        from virgilio.access import Access
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            args = (home,'127.0.0.1','127.0.0.1/32','eth0','demo',secrets.token_urlsafe(24))
            with patch.dict(os.environ,HOME=folder):
                install(*args)
                config = home/'.config/imac-hub'
                preflight(config,home/'.local/state/sentinel-home')
                access = Access(config,home/'unused.db')
                self.assertEqual(access.login('127.0.0.1',dict(user='demo',password=args[-1]))[0],200)
                with self.assertRaises(FileExistsError):
                    install(*args)
                self.assertIn('HUB_SHARES=\n',(config/'hub.env').read_text())
                self.assertFalse((home/'.local/share/imac-hub/private').exists())
