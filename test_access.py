import io
import json
import secrets
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from sentinel.access import Access, account


class SessionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.password = secrets.token_urlsafe(22)
        users = {'demo': account(self.password,'reader')}
        (root/'accounts.json').write_text(json.dumps(users))
        with patch('ssl.SSLContext.load_cert_chain'):
            self.access = Access(root,root/'empty.db')
        self.cookie = ''

    def request(self,path,data=None,csrf='',origin='https://localhost'):
        headers = Message()
        headers['Host']='localhost'
        headers['Origin']=origin
        headers['Cookie']=self.cookie
        headers['X-CSRF-Token']=csrf
        headers['Content-Type']='application/json'
        raw = json.dumps(data).encode()
        headers['Content-Length']=str(len(raw))
        return self.access.route(SimpleNamespace(
            headers=headers, path='/api/'+path, command='GET' if data is None else 'POST',
            client_address=('127.0.0.1',1), rfile=io.BytesIO(raw)))

    def login(self):
        code,_,cookie = self.request('login',dict(user='demo',password=self.password))
        self.assertEqual(code,200)
        for flag in ('Secure','HttpOnly','SameSite=Strict'):
            self.assertIn(flag,cookie)
        self.cookie = cookie.split(';')[0]
        return self.request('session')[1]['csrf']

    def test_origin_and_logout(self):
        self.assertEqual(self.request('v1/center')[0],401)
        self.assertEqual(self.request('v1/center/read',{})[0],401)
        self.assertEqual(self.request('v1/overview')[0],401)
        self.assertEqual(self.request('v1/timeline')[0],401)
        self.assertEqual(self.request('v1/profile')[0],401)
        self.assertEqual(self.request('v1/behavior')[0],401)
        self.assertEqual(self.request('v1/health')[0],401)
        self.assertEqual(self.request('v1/devices')[0],401)
        self.assertEqual(self.request('v1/incidents')[0],401)
        self.assertEqual(self.request('v1/rules')[0],401)
        self.assertEqual(self.request('login',{},origin='https://other.invalid')[0],403)
        token = self.login()
        self.assertEqual(self.request('v1/center/read',{})[0],403)
        self.assertEqual(self.request('logout',{})[0],403)
        self.assertEqual(self.request('v1/devices',{},token)[0],403)
        self.assertEqual(self.request('v1/incidents',{},token)[0],403)
        self.assertEqual(self.request('v1/rules',{},token)[0],403)
        self.assertEqual(self.request('logout',{},token)[0],200)
        self.assertEqual(self.request('session')[0],401)

    def test_invalid_credentials_file(self):
        folder = self.access.db.parent
        (folder/'accounts.json').write_text(json.dumps({'demo':{'role':'admin','salt':'x','hash':''}}))
        with self.assertRaises(ValueError):
            Access(folder,self.access.db)

    def test_expiry(self):
        self.login()
        with patch('sentinel.access.time.monotonic',return_value=float('inf')):
            self.assertEqual(self.request('session')[0],401)
            self.assertFalse(self.access.sessions)
