"""Local accounts, bounded in-memory sessions and HTTPS-only endpoints."""
import hashlib
import json
import secrets
import sqlite3
import ssl
import threading
import time
from contextlib import closing
from http.cookies import SimpleCookie, CookieError
from urllib.parse import urlsplit, parse_qsl

from . import activity, api, investigation, behavior, center, health, presence, incidents, correlation

COOKIE = '__Host-sentinel'
FLAGS = '; Secure; HttpOnly; SameSite=Strict; Path=/'


def digest(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 600000).hex()


def account(password, role):
    if role not in ('admin','reader') or not 14 <= len(password) <= 256:
        raise ValueError('Invalid role or password length')
    salt = secrets.token_hex(16)
    return dict(role=role,salt=salt,hash=digest(password,salt))


class Access:
    def __init__(self, folder, database):
        self.db = database
        self.users = json.loads((folder/'accounts.json').read_text(encoding='utf8'))
        if (not isinstance(self.users,dict) or not self.users
                or any(not isinstance(u,dict) or u.get('role') not in ('reader','admin')
                       or not isinstance(u.get('salt'),str) or not isinstance(u.get('hash'),str)
                       or len(u['salt'])!=32 or len(u['hash'])!=64
                       or any(c not in '0123456789abcdef' for c in u['salt']+u['hash'])
                       for u in self.users.values())):
            raise ValueError('Invalid accounts')
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.context.load_cert_chain(folder/'cert.pem',folder/'key.pem')
        self.sessions = {}
        self.attempts = {}
        self.lock = threading.Lock()

    def login(self, ip, data):
        name, password = data['user'], data['password']
        if not isinstance(name,str) or not isinstance(password,str) or len(password)>256:
            raise ValueError
        with self.lock:
            now = time.monotonic()
            self.attempts = {k:v for k,v in self.attempts.items() if v[0]>now}
            until,count = self.attempts.get(ip,(now+60,0))
            if count>=6:
                return 429,{},None
            self.attempts[ip]=(until,count+1)
            user = self.users.get(name)
            test = user or next(iter(self.users.values()))
            valid = secrets.compare_digest(digest(password,test['salt']),test['hash'])
            if not user or not valid:
                return 401,{},None
            del self.attempts[ip]
            self.sessions = {k:v for k,v in self.sessions.items() if v['expires']>now}
            if len(self.sessions)>=64:
                self.sessions.pop(next(iter(self.sessions)))
            sid = secrets.token_urlsafe(32)
            self.sessions[sid]=dict(user=name,role=user['role'],csrf=secrets.token_urlsafe(32),
                                    expires=now+1800)
            return 200,{},COOKIE+'='+sid+FLAGS+'; Max-Age=1800'

    def route(self, req):
        path = urlsplit(req.path)
        q = dict(parse_qsl(path.query,max_num_fields=8))
        write = req.command=='POST'
        if write:
            if (req.headers.get('Origin') != 'https://'+req.headers['Host']
                    or req.headers.get_content_type()!='application/json'
                    or req.headers.get('Transfer-Encoding')):
                return 403,{},None
            size = int(req.headers.get('Content-Length','0'))
            if not 0<size<=4096:
                return 400,{},None
            raw = req.rfile.read(size)
            if len(raw)!=size:
                raise ValueError
            data = json.loads(raw)
            if not isinstance(data,dict):
                raise ValueError
            if path.path=='/api/login':
                return self.login(req.client_address[0],data)
        cookie = SimpleCookie(req.headers.get('Cookie','')).get(COOKIE)
        sid = cookie.value if cookie else ''
        with self.lock:
            session = self.sessions.get(sid)
            if not session or session['expires']<=time.monotonic():
                self.sessions.pop(sid,None)
                return 401,{},None
            if write:
                if not secrets.compare_digest(req.headers.get('X-CSRF-Token',''),session['csrf']):
                    return 403,{},None
                if path.path=='/api/logout':
                    del self.sessions[sid]
                    return 200,{},COOKIE+'='+FLAGS+'; Max-Age=0'
                if session['role']!='admin' and path.path!='/api/v1/center/read':
                    return 403,{},None
        return self.authenticated(path,q,data if write else None,session)

    def authenticated(self, path, q, data, session):
        write = data is not None
        if not write and path.path=='/api/session':
            return 200,session,None
        with closing(sqlite3.connect(self.db.resolve().as_uri()+'?mode=rw',uri=True,timeout=2)) as db:
            if not write and path.path=='/api/v1/timeline':
                result = investigation.timeline(db,q,int(time.time()))
            elif not write and path.path=='/api/v1/profile':
                result = investigation.profile(db,q['mac'],int(time.time()))
            elif not write and path.path=='/api/v1/behavior':
                result = behavior.view(db,int(time.time()))
            elif not write and path.path=='/api/v1/center':
                result = center.inbox(db,session['user'],int(time.time()))
            elif write and path.path=='/api/v1/center/read':
                result = center.mark(db,session['user'],data,int(time.time()))
            elif not write and path.path=='/api/v1/health':
                result = health.view(db, int(time.time()))
            elif not write and path.path=='/api/v1/overview':
                result = api.overview(db, int(time.time()))
                result['activity'] = activity.health(db, int(time.time()))
            elif path.path=='/api/v1/rules':
                result = (correlation.configure(db,data['rule'],data,session['user'])
                          if write else correlation.rules(db))
            elif path.path=='/api/v1/incidents':
                if write:
                    result = incidents.write(db,data,session['user'])
                elif 'id' in q:
                    result = incidents.detail(db,int(q['id']))
                else:
                    result = incidents.listing(db,q.get('status',''),q.get('before'),
                                               q.get('text',''),q.get('severity',''),q.get('origin',''))
            elif path.path=='/api/v1/devices':
                result = api.register(db,data,session['user']) if write else api.devices(db)
            elif not write and path.path=='/api/v1/activity':
                result = presence.history(db,q['mac'],q.get('before'))
            elif not write and path.path=='/api/v1/audit':
                result = api.audit(db,q['mac'])
            elif not write and path.path=='/api/v1/events':
                result = api.history(db,q)
            else:
                return 404,{},None
            return 200,result,None

    def handle(self, req):
        try:
            code,body,cookie = self.route(req)
        except FileExistsError:
            code,body,cookie = 409,{},None
        except (ValueError,TypeError,AttributeError,KeyError,OverflowError,CookieError,RecursionError):
            code,body,cookie = 400,{},None
        except sqlite3.Error:
            code,body,cookie = 503,{},None
        req.reply(json.dumps(body).encode(),'application/json',code,cookie)
