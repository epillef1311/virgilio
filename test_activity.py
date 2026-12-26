import json
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sentinel import activity, api, monitor, storage


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        storage.initialize(self.db)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'relay.json'

    def test_signals(self):
        for source, message, kind in [
            ('jellyfin', 'UserManager: Authentication request for demo has succeeded.', 'success'),
            ('jellyfin', 'Authentication request for demo has been denied (IP: 192.0.2.4).','failure'),
            ('jellyfin', 'SessionManager: Playback stopped reported by app for private-title','playback'),
            ('samba', '{"type":"Authentication","Authentication":{"status":"NT_STATUS_OK"}}','success'),
            ('samba', '{"type":"Authentication","Authentication":{"status":"NT_STATUS_LOGON_FAILURE"}}','failure'),
            ('samba', '{"type":"Authorization","Authorization":{"serviceDescription":"SMB2"}}','session'),
            ('debian', 'pam_unix(login:session): session opened for user demo','session'),
            ('debian', 'pam_unix(sudo:auth): authentication failure; user=demo','failure'),
            ('debian', 'pam_unix(sudo:session): session opened for user root','sudo'),
            ('debian', 'pam_unix(login:session): session closed for user demo','closed'),
            ('debian', 'pam_unix(sshd:session): session opened for user demo',None),
            ('samba', 'not JSON',None),
        ]:
            with self.subTest(source=source,message=message):
                self.assertEqual(activity.classify(source,message),kind)

    def test_jellyfin_console_prefixes(self):
        for prefix in ('[INF] ', '[12:30:01] [INF] [42] ',
                       '[INF] Jellyfin.Server.Implementations.Users.UserManager: ',
                       '\x1b[32m[INF]\x1b[0m '):
            self.assertEqual(activity.classify('jellyfin', prefix+'Authentication request for demo has succeeded.'), 'success')
        self.assertEqual(activity.classify('jellyfin','[INF] Playback stopped for demo'), 'playback')
        self.assertEqual(activity.classify('jellyfin','[INF] Playback session stopped for demo'), 'playback')
        self.assertEqual(activity.classify('jellyfin','[INF] User demo stopped playback of Example at 12000 ms'), 'playback')
        self.assertIsNone(activity.classify('jellyfin','[INF] User demo started playback of Example'))
        self.assertIsNone(activity.classify('jellyfin','[INF] Playback started for demo'))
        self.assertIsNone(activity.classify('jellyfin','[INF] Title: Authentication request for demo has succeeded.'))

    def test_replay_and_privacy(self):
        line=json.dumps({'__REALTIME_TIMESTAMP':'541000000',
                         'MESSAGE':'Authentication request for demo has been denied (IP: 192.0.2.4).'})
        data=activity.aggregate('jellyfin',[line,line],600)
        report={'ts':600,'sources':{'jellyfin':data}}
        self.path.write_text(json.dumps(report))
        for now in [601,630]:
            with self.db:
                activity.ingest(self.db,now,self.path)
        rows=api.history(self.db,{'code':'auth_jellyfin'})['rows']
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0][:3],(540,1,'Revisar'))
        self.assertIn('2',rows[0][3])
        for secret in ['demo','192.0.2.4']:
            self.assertNotIn(secret,str(report)+str(rows))
        self.assertFalse(monitor.collect(self.db,630,{},{},set(),[],None)['events'])
        self.assertEqual(activity.health(self.db,630)['jellyfin']['status'],'ok')
        self.assertEqual(activity.health(self.db,750)['jellyfin']['status'],'stale')

    def test_collector_states(self):
        self.assertEqual(activity.aggregate('debian',[],600)['status'],'empty')
        unknown=json.dumps({'__REALTIME_TIMESTAMP':'541000000','MESSAGE':'other'})
        self.assertEqual(activity.aggregate('debian',[unknown],600)['status'],'unknown')
        self.assertEqual(activity.aggregate('debian',[unknown]*501,600)['status'],'partial')
        with patch('subprocess.run',side_effect=PermissionError):
            self.assertEqual(activity.read_source('debian',600)['status'],'denied')
        activity.ingest(self.db,600,None)
        self.assertEqual(activity.health(self.db,600)['samba']['status'],'off')
        activity.ingest(self.db,600,self.path)
        self.assertEqual(activity.health(self.db,600)['samba']['status'],'missing')
        self.path.write_text('invalid')
        activity.ingest(self.db,600,self.path)
        self.assertEqual(activity.health(self.db,600)['samba']['status'],'error')

    def test_journal_query_and_permission_warning(self):
        def response(out=b'', err=b''):
            return subprocess.CompletedProcess([], 0, stdout=out, stderr=err)
        with patch('subprocess.run', return_value=response(err=b'not seeing messages')):
            self.assertEqual(activity.read_source('samba',600)['status'],'denied')
        line=json.dumps({'__REALTIME_TIMESTAMP':'599999999',
                         'MESSAGE':'pam_unix(login:auth): authentication failure; user=demo'})
        with patch('subprocess.run',side_effect=[response(),response(line.encode())]) as run:
            self.assertEqual(activity.read_source('debian',600),
                             {'status':'ok','rows':[[540,'failure',1]]})
            self.assertIn('--since=@300',run.call_args.args[0])
            self.assertIn('_COMM=login',run.call_args.args[0])

    def test_recovery_invalid_source_and_rollback(self):
        def ingest(n):
            values={'samba':{'status':'ok','rows':[[540,'sudo',1]]},
                    'debian':{'status':'ok','rows':[[540,'sudo',n]]}}
            self.path.write_text(json.dumps(dict(ts=600,sources=values)))
            activity.ingest(self.db,605,self.path)
        ingest(2)
        self.db.rollback()
        self.assertEqual(api.history(self.db,{})['rows'],[])
        ingest(2)
        ingest(3)
        ingest(2)
        self.assertEqual(activity.health(self.db,610)['samba']['status'],'error')
        messages=[r[3] for r in api.history(self.db,{'code':'auth_debian'})['rows']]
        self.assertEqual(sorted(m[-1] for m in messages),['1','2'])
        activity.ingest(self.db,705,self.path)
        self.assertEqual(activity.health(self.db,705)['debian']['status'],'stale')
        self.assertEqual(activity.health(self.db,705)['debian']['count'],None)

    def test_no_private_events_in_public_feed(self):
        storage.change(self.db,500,'cpu','1','Synthetic',initial=True)
        self.db.execute("INSERT INTO events(ts,level,message,code) VALUES(550,'Info','Private','auth_samba')")
        summary=monitor.collect(self.db,600,{},{},set(),[],None)
        self.assertEqual([row[2] for row in summary['events']],['Synthetic'])
