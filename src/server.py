import collections
import datetime
import glob
import http.client
import http.server
import ipaddress
import json
import os
import re
import runpy
from pathlib import Path
import socket
import ssl
import threading
import time

HOST = str(ipaddress.IPv4Address(os.getenv('HUB_HOST', '127.0.0.1')))
INTERFACE = os.getenv('HUB_INTERFACE', 'eth0')


def shares(value):
    result = []
    for entry in value.split(',') if value else []:
        if not re.fullmatch(r'[A-Za-z]:[^:/\\\x00-\x1f]+', entry):
            raise ValueError('Invalid HUB_SHARES')
        letter, name = entry.split(':')
        if not name.strip() or name in ('.', '..') or any(x[0] == letter.upper() for x in result):
            raise ValueError('Invalid HUB_SHARES')
        result.append([letter.upper(), name])
    return json.dumps(result).encode()


SHARES = shares(os.getenv('HUB_SHARES', ''))
PORT = 8787
LAN = ipaddress.IPv4Network(os.getenv('HUB_LAN', '127.0.0.1/32'))
if not re.fullmatch(r'[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,14}', INTERFACE):
    raise ValueError('Invalid HUB_INTERFACE')
if (ipaddress.IPv4Address(HOST) not in LAN or HOST == '0.0.0.0'
        or LAN.prefixlen == 0 or LAN.is_multicast):
    raise ValueError('Invalid HUB_HOST or HUB_LAN')
FRONTEND = Path(__file__).resolve().parents[1]/'frontend'
PAGE = (FRONTEND/'pages/index.html').read_bytes()
data = b'{}'
security = (0, b'{}')


def publish(snapshot):
    global security
    # Legacy records and future extensions may contain private free text.
    fields = ('ts','observed','unknown','enrolled','ssh','ssh_accepted','checked')
    public = {key:snapshot[key] for key in fields if key in snapshot and
              (type(snapshot[key]) is int or snapshot[key] is None)}
    if snapshot.get('ssh_status') in ('ok','denied','error','partial'):
        public['ssh_status'] = snapshot['ssh_status']
    if 'ts' in public:
        labels = {'Info':'Evento informativo','Revisar':'Evento para revisão',
                  'Atenção':'Alerta de segurança','Crítico':'Alerta crítico'}
        public['events'] = [(ts,level,labels[level]) for ts,level,_ in snapshot.get('events',[])[:6]
                            if type(ts) is int and level in labels]
    security = (time.monotonic(), json.dumps(public).encode())


def monitor():
    backend = runpy.run_path(str(Path(__file__).with_name('bootstrap.py')))
    backend['run'](lambda: json.loads(data), publish, LAN)


def read(path):
    return Path(path).read_text().strip()


def counters():
    cpu = list(map(int, read('/proc/stat').splitlines()[0].split()[1:9]))
    net = f'/sys/class/net/{INTERFACE}/statistics/'
    return (time.monotonic(), sum(cpu), cpu[3]+cpu[4],
            int(read(net+'rx_bytes')), int(read(net+'tx_bytes')))


def status(port, path):
    try:
        if port == 445:
            with socket.create_connection(('127.0.0.1', port), 1):
                return True
        conn = http.client.HTTPConnection('127.0.0.1', port, timeout=1)
        try:
            conn.request('GET', path)
            return conn.getresponse().status == 200
        finally:
            conn.close()
    except (OSError, http.client.HTTPException):
        return False


def temperature():
    for name in glob.glob('/sys/class/hwmon/hwmon*/name'):
        try:
            if read(name) == 'coretemp':
                return round(int(read(Path(name).with_name('temp1_input')))/1000)
        except (OSError, ValueError):
            continue


def sample():
    global data
    history = collections.deque(maxlen=60)
    prev = counters()
    services = []
    due = 0
    while True:
        time.sleep(2)
        try:
            now = counters()
            dt, total, idle, rx, tx = (a-b for a,b in zip(now,prev))
            prev = now
            history.append([round(100*(1-idle/max(total,1)),1),
                            max(0,round(rx*8/dt/1e6,3)), max(0,round(tx*8/dt/1e6,3))])
            mem = {line.split(':')[0]: int(line.split()[1]) for line in read('/proc/meminfo').splitlines()}
            disk = os.statvfs('/srv')
            if now[0] >= due:
                services = [status(8096,'/health'),status(8080,'/'),status(445,None)]
                due = now[0]+12
            data = json.dumps(dict(history=list(history), services=services,
                temp=temperature(), uptime=int(float(read('/proc/uptime').split()[0])),
                ram=[(mem['MemTotal']-mem['MemAvailable'])/2**20,mem['MemTotal']/2**20],
                disk=[(disk.f_blocks-disk.f_bfree)*disk.f_frsize/2**30,
                      disk.f_bavail*disk.f_frsize/2**30],
                time=datetime.datetime.now().strftime('%H:%M:%S'))).encode()
        except (OSError, ValueError, KeyError):
            data = b'{}'


class Local(http.server.ThreadingHTTPServer):
    access = None

    def finish_request(self, request, address):
        if not self.access:
            return super().finish_request(request,address)
        try:
            with self.access.context.wrap_socket(request, server_side=True) as secure:
                super().finish_request(secure,address)
        except (ssl.SSLError, TimeoutError, ConnectionError):
            pass

    def verify_request(self, request, address):
        request.settimeout(5)
        return ipaddress.ip_address(address[0]) in LAN


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = 'Hub'
    sys_version = ''

    def end_headers(self):
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Permissions-Policy','camera=(), microphone=(), geolocation=()')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        super().end_headers()

    def do_POST(self):
        if self.headers.get('Host') != f'{HOST}:{PORT}' or not self.server.access:
            return self.send_error(403)
        self.server.access.handle(self)

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get('Host') != f'{HOST}:{PORT}':
            return self.send_error(403)
        if self.path == '/':
            content, mime = PAGE, 'text/html'
        elif self.server.access and self.path == '/seguranca':
            content, mime = (FRONTEND/'pages/security.html').read_bytes(), 'text/html'
        elif self.server.access and self.path in {
            '/ui/core.js', '/ui/theme.js', '/ui/security.css', '/ui/navigation.js', '/ui/dashboard.js',
            '/ui/app.js', '/ui/cases.js', '/ui/events.js', '/ui/devices.js', '/ui/rules.js', '/ui/health.js',
            '/ui/center.js', '/ui/behavior.js', '/ui/investigation.js'
        }:
            folder = 'styles' if self.path.endswith('.css') else 'scripts'
            content = (FRONTEND / folder / Path(self.path).name).read_bytes()
            mime = 'text/css' if self.path.endswith('.css') else 'text/javascript'
        elif self.server.access and self.path.startswith('/api/'):
            return self.server.access.handle(self)
        elif self.path == '/shares':
            content, mime = SHARES, 'application/json'
        elif self.path == '/status':
            content, mime = data, 'application/json'
        elif self.path == '/sentinel':
            updated, snapshot = security
            content = snapshot if time.monotonic() - updated < 100 else b'{}'
            mime = 'application/json'
        else:
            return self.send_error(404)
        self.reply(content,mime)

    def reply(self,content,mime,code=200,cookie=None):
        self.send_response(code)
        if cookie:
            self.send_header('Set-Cookie',cookie)
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        scripts = "'unsafe-inline'" if self.path == '/' else "'self'"
        self.send_header('Content-Security-Policy', f"default-src 'self'; script-src {scripts}; style-src 'self' 'unsafe-inline'; img-src data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(content)


def require_tls(config):
    return (not ipaddress.ip_address(HOST).is_loopback or os.getenv('HUB_TLS')=='1'
            or any((config/f).exists() for f in ('accounts.json','cert.pem','key.pem')))


if __name__ == '__main__':
    with Local((HOST, PORT), Handler) as server:
        config = Path.home()/'.config/imac-hub'
        if require_tls(config):
            access = runpy.run_path(str(Path(__file__).with_name('bootstrap.py')))['Access']
            server.access = access(config,Path.home()/'.local/state/sentinel-home/events.db')
        threading.Thread(target=sample,daemon=True).start()
        threading.Thread(target=monitor,daemon=True).start()
        server.serve_forever()
