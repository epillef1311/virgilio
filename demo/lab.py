"""Replay fixed observations through VIRGILIO. No host or demo database access."""
from contextlib import closing
import sqlite3
from virgilio import behavior, correlation, incidents, monitor, presence, storage

DAY = 86400
BASE = 20000 * DAY
DEVICE = '02:00:00:00:00:01'

# Display text, teaching prompt, and simulated observations in chronological order.
SCENARIOS = {
    'ssh': ('Falhas SSH', 'Quando o contador deve abrir um incidente?',
            'Uma janela de 5 minutos já agrega as falhas. Não some leituras sobrepostas.',
            'O contador não identifica a origem. Verifique se havia credenciais desatualizadas ou acessos aceitos no intervalo.',
            [(0, '4 falhas na janela', 4), (30, 'Leitura indisponível', None),
             (60, '5 falhas na janela', 5)]),
    'network': ('Dispositivos', 'Por que o quarto endereço dispara a regra?',
                'Cada endereço em revisão conta uma vez. O sinal no início exato da janela já expirou.',
                'Compare os horários com o inventário. Um endereço aleatório pode pertencer a um dispositivo conhecido.',
                [(1, 'Endereço A observado', 1), (301, 'B e C aparecem. A expira.', 3),
                 (302, 'Endereço D observado', 4)]),
    'keys': ('Integridade', 'O que uma alteração em authorized_keys comprova?',
             'O monitor compara o estado anterior do arquivo com o atual. Aqui ele usa apenas bytes fictícios em memória.',
             'Compare com uma referência confiável e consulte o registro de manutenção. A mudança não identifica o autor.',
             [(0, 'Referência inicial', b'baseline'), (30, 'Conteúdo inalterado', b'baseline'),
              (60, 'Conteúdo diferente', b'changed')]),
    'services': ('Serviços', 'Quantos serviços distintos ficaram indisponíveis?',
                 'A regra conta serviços distintos em falha na janela. Leituras repetidas do mesmo serviço não aumentam o total.',
                 'Verifique manutenção e dependências em comum. Duas quedas próximas podem ter causas diferentes.',
                 [(0, 'Jellyfin indisponível', [False, True]), (30, 'Jellyfin continua indisponível', [False, True]),
                  (60, 'qBittorrent também indisponível', [False, False])]),
    'behavior': ('Presença', 'Um horário incomum muda a confiança?',
                 'O perfil compara a hora UTC e as horas vizinhas com pelo menos 7 dias de presença confirmada nos 14 anteriores.',
                 'Confira fuso horário e rotina. Presença não comprova login. O caso é manual e o cadastro permanece em revisão.',
                 [(5*DAY, '6 dias à meia-noite UTC', range(6)), (7*DAY, '8 dias à meia-noite UTC', range(6,8)),
                  (8*DAY+36000, 'Dia 9 às 10h UTC', [8])])
}


class Sample:
    name = 'authorized_keys'

    def __init__(self, content):
        self.content = content

    def __str__(self):
        return self.name

    def read_bytes(self):
        return self.content


def observe(db, key, now, value):
    if key == 'behavior':
        for day in value:
            ts = BASE + day*DAY if day < 8 else now
            presence.record(db,ts,{DEVICE:['192.0.2.1']},{(DEVICE,'192.0.2.1')})
            behavior.tick(db,ts)
        return behavior.view(db,now)['devices'][0]['score']
    devices = [f'02:00:00:00:00:{i:02x}' for i in range(1,value+1)] if key=='network' else []
    monitor.collect(db,now,{'services':value if key=='services' else []},
                    devices,set(),[Sample(value)] if key=='keys' else [],value if key=='ssh' else None)


def replay(data):
    if not isinstance(data,dict) or not {'scenario','step'} <= data.keys():
        raise ValueError
    key, step = data['scenario'], data['step']
    action, note = data.get('action',''), data.get('note','')
    if not isinstance(key,str) or key not in SCENARIOS or set(data)-{'scenario','step','action','note'}:
        raise ValueError
    title, question, explanation, guide, steps = SCENARIOS[key]
    if type(step) is not int or not 0<=step<=len(steps):
        raise ValueError
    if action not in ('','investigate','resolve','dismiss') or (action and step!=len(steps)):
        raise ValueError
    if not isinstance(note,str) or len(note)>400 or bool(note.strip())!=(action in incidents.CLOSED):
        raise ValueError
    with closing(sqlite3.connect(':memory:')) as db, db:
        storage.initialize(db)
        if key=='behavior':
            db.execute("INSERT INTO devices(mac,name,trusted) VALUES(?,'Demo',0)",(DEVICE,))
        rule = correlation.rules(db).get(key)
        rows = []
        for offset, label, value in steps[:step]:
            now = BASE + offset
            score = observe(db,key,now,value)
            events = [dict(id=i,message=m,level=l) for i,m,l in db.execute(
                'SELECT id,message,level FROM events WHERE ts=? ORDER BY id',(now,))]
            rows.append(dict(offset=offset,label=label,events=events,score=score,
                             missing=key=='ssh' and value is None))
        if action and key=='behavior':
            event = db.execute("SELECT id FROM events WHERE code='behavior' AND ts=?",(now,)).fetchone()[0]
            incidents.append(db,dict(action='open',event=event,ts=now,title='Presença incomum',
                                     severity='Média'),'demo',now+1)
        case = None
        for ident, in db.execute('SELECT id FROM incidents'):
            case = incidents.detail(db,ident)
            if action:
                incidents.append(db,dict(action='investigate',id=ident,revision=case['revision']),'demo',now+2)
                if action in incidents.CLOSED:
                    incidents.append(db,dict(action=action,id=ident,revision=case['revision']+1,note=note),
                                     'demo',now+3)
                case = incidents.detail(db,ident)
        return dict(scenario=key,title=title,question=question,explanation=explanation,
                    guide=guide if action else '',rule=rule,steps=len(steps),rows=rows,case=case,
                    score=behavior.view(db,now)['devices'][0]['score'] if key=='behavior' and step else None)
