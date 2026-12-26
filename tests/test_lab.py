"""Disposable observations, authorization and deployment boundaries."""
import io
import json
import sqlite3
import tempfile
import time
import unittest
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import demo
import lab
from distribution import PUBLIC, RUNTIME, ROOT
from virgilio import access, correlation


class LabTests(unittest.TestCase):
    def test_rules_use_real_evidence(self):
        for key, count in [('ssh',1),('network',3),('services',2),('keys',1)]:
            with self.subTest(key=key):
                for step in range(3):
                    self.assertIsNone(lab.replay(dict(scenario=key,step=step))['case'])
                run=lab.replay(dict(scenario=key,step=3))
                case=run['case']
                self.assertEqual(case['rule'],key)
                self.assertEqual(case['severity'],run['rule']['severity'])
                events={e['id']:e['message'] for row in run['rows'] for e in row['events']}
                self.assertEqual(len(case['timeline']),count)
                for entry in case['timeline']:
                    self.assertEqual(entry['message'],events[entry['event']])
                if key=='network':
                    self.assertNotIn(1,[e['event'] for e in case['timeline']])

    def test_threshold_changes_result(self):
        strict=('SSH',6,300,'Alta',500)
        with patch.dict(correlation.DEFAULTS,ssh=strict):
            self.assertIsNone(lab.replay(dict(scenario='ssh',step=3))['case'])

    def test_manual_behavior(self):
        run=dict(scenario='behavior',step=3)
        self.assertIsNone(lab.replay(dict(run,step=1))['score'])
        self.assertEqual(lab.replay(dict(run,step=2))['score'],0)
        self.assertIsNone(lab.replay(run)['case'])
        self.assertEqual(lab.replay(run)['score'],30)
        self.assertEqual(lab.replay(dict(run,action='dismiss',note='Demo'))['score'],0)
        self.assertEqual(lab.replay(dict(run,action='resolve',note='Demo'))['score'],30)

    def test_decisions_are_disposable(self):
        for key in lab.SCENARIOS:
            data=dict(scenario=key,step=3)
            self.assertEqual(lab.replay(dict(data,action='investigate'))['case']['status'],'investigate')
            for action in ('resolve','dismiss'):
                result=lab.replay(dict(data,action=action,note='Fictício'))['case']
                self.assertEqual(result['status'],action)
                self.assertEqual(result['timeline'][-1]['note'],'Fictício')
            initial=lab.replay(dict(data,step=0))
            self.assertEqual(initial['rows'],[])
            self.assertNotIn('Fictício',str(initial))

    def test_invalid_input(self):
        for change in [dict(step=-1),dict(step=True),dict(step=4),dict(scenario='../'),
                       dict(path='file'),dict(action='investigate',step=1),dict(action='other'),
                       dict(action='resolve',note=' '),dict(action='dismiss',note='x'*401)]:
            with self.assertRaises(ValueError):
                lab.replay(dict(dict(step=3,scenario='ssh'),**change))

    def test_distribution_boundary(self):
        self.assertFalse(any(p.startswith('demo/') for p in RUNTIME))
        for asset in ('lab.py','lab.css','lab.js','lab.html','lab-link.html'):
            self.assertIn('demo/'+asset,PUBLIC)
        self.assertNotIn('#lab"',(ROOT/'frontend/pages/security.html').read_text(encoding='utf8'))


class LabAccessTests(unittest.TestCase):
    def test_demo_only_with_admin_session(self):
        with tempfile.TemporaryDirectory() as folder, patch('ssl.SSLContext.load_cert_chain'):
            root=Path(folder)
            (root/'accounts.json').write_text(json.dumps({'demo':access.account('synthetic demo only','admin')}))
            db=root/'demo.db'
            sqlite3.connect(db).close()
            def request(service,role='admin',token='example',origin='https://localhost'):
                headers=Message()
                headers['Content-Type']='application/json'
                headers['Host']='localhost'
                headers['Origin']=origin
                headers['X-CSRF-Token']=token
                headers['Cookie']=access.COOKIE+'=sample'
                if role:
                    service.sessions['sample']=dict(user='demo',role=role,csrf='example',
                                                    expires=time.monotonic()+60)
                payload=json.dumps(dict(step=3,scenario='ssh')).encode()
                headers['Content-Length']=str(len(payload))
                req=SimpleNamespace(command='POST',path='/api/v1/lab',headers=headers,rfile=io.BytesIO(payload))
                return service.route(req)[0]
            service=demo.DemoAccess(root,db)
            self.assertEqual(request(service,None),401)
            self.assertEqual(request(service,'reader'),403)
            self.assertEqual(request(service,token=''),403)
            self.assertEqual(request(service,origin='https://other.invalid'),403)
            self.assertEqual(request(service),200)
            self.assertEqual(request(access.Access(root,db)),404)
            self.assertEqual(db.read_bytes(),b'')
