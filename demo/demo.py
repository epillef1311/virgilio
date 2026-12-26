"""Disposable, loopback-only demo. Never start the host collectors."""
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

if __name__=='__main__':
    sys.path[:0] = [str(Path(__file__).resolve().parents[1]/p) for p in ('src','scripts')]

from virgilio import access, behavior, center, health, incidents, presence, storage

DAY = 86400


def seed(db, folder, now):
    storage.upgrade(db,folder)
    devices = {}
    for i,name in enumerate(('Estação de estudo','Servidor de mídia','Tablet','Sensor de sala',''),1):
        mac = f'02:00:00:00:00:{i:02x}'
        ip = f'192.0.2.{10+i}'
        devices[mac] = {ip}
        db.execute('INSERT INTO devices(mac,name,trusted) VALUES(?,?,?)',(mac,name,bool(name)))
        for key,value in [('mac:',str(not name)),('ip:',ip),('host:','dns demo'+str(i)+'.example')]:
            db.execute('INSERT INTO state VALUES(?,?,?)',(key+mac,value,now))
        behavior.save(db,'pattern:device:'+mac,dict(last=now,hours={str(now//DAY-j):1 for j in range(1,11)}),now)
    evidence = {(mac,next(iter(ips))) for mac,ips in devices.items()}
    presence.record(db,now,devices,evidence)
    for day in range(14,0,-1):
        ts = now-day*DAY
        for i in range(2+day%6):
            db.execute("INSERT INTO events(ts,level,message,code) VALUES(?,'Info','Serviço disponível','Samba')",(ts+i,))
    for i,(message,code,level,device) in enumerate([
        ('Horário incomum de presença (+30)','behavior','Atenção',1),
        ('Autenticações recusadas no exemplo','auth_samba','Revisar',None),
        ('Dispositivo fora do inventário','mac','Revisar',5)]):
        ts=now-300*(i+1)
        event=db.execute('INSERT INTO events(ts,level,message,code,device_id) VALUES(?,?,?,?,?)',
                         (ts,level,message,code,device)).lastrowid
        incidents.append(db,dict(action='open',event=event,ts=ts,title=message,
                                 severity=('Alta','Média','Baixa')[i]),'demo',ts+10)
    for i in reversed(range(96)):
        sample=dict(history=[[18+(i*7)%27,0,0]],temp=46,ram=[6,16],uptime=345678,services=[True]*3)
        health.save(db,now-i*900,sample,[dict(label='Sistema',used=126,free=374)],None)
    for name,count in [('jellyfin',3),('samba',1),('debian',2)]:
        behavior.save(db,'source:'+name,['ok',count],now)
    behavior.save(db,'pattern:latest',dict(ts=now,metrics=behavior.metrics(db,now)),now)
    center.tick(db,now)
    db.commit()
    return sample


def main():
    os.umask(0o077)
    for key in list(os.environ):
        if key.startswith('HUB_'):
            del os.environ[key]
    with tempfile.TemporaryDirectory(prefix='virgilio-demo-') as tmp:
        folder=Path(tmp)
        os.environ.update(HOME=tmp,USERPROFILE=tmp)
        import server
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                        '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1',
                        '-keyout',str(folder/'key.pem'),'-out',str(folder/'cert.pem')],
                       check=True,stderr=subprocess.DEVNULL)
        password=secrets.token_urlsafe(20)
        (folder/'accounts.json').write_text(json.dumps({'demo':access.account(password,'admin')}))
        with closing(sqlite3.connect(folder/'events.db')) as db:
            sample=seed(db,folder,int(time.time()))
            events=db.execute('SELECT ts,level,message FROM events ORDER BY ts DESC LIMIT 6').fetchall()
        sample.update(time='12:00:00',disk=[126,374])
        server.data=json.dumps(sample).encode()
        server.PAGE=server.PAGE.replace(b'<html ',b'<html data-demo ',1)
        with server.Local(('127.0.0.1',0),server.Handler) as hub:
            server.PORT=hub.server_port
            hub.access=access.Access(folder,folder/'events.db')
            def update():
                server.publish(dict(ts=int(time.time()),observed=5,unknown=1,enrolled=4,
                                    ssh=0,ssh_accepted=3,ssh_status='ok',checked=28,events=events))
            update()
            stop=threading.Event()
            def refresh():
                while not stop.wait(30):
                    update()
            threading.Thread(target=refresh,daemon=True).start()
            print(f'https://127.0.0.1:{server.PORT}/seguranca',flush=True)
            print('demo',password,flush=True)
            try:
                hub.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                stop.set()


if __name__=='__main__':
    main()
