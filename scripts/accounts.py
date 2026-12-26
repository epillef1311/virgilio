"""Run interactively as the user who owns the Hub."""
import getpass
import json
import os
from pathlib import Path
import re
import sys
if __name__ == '__main__':
    sys.path[:0] = [str(Path(__file__).resolve().parents[1]/p) for p in ('src','scripts')]
from virgilio.access import account

if __name__ == '__main__':
    os.umask(0o077)
    folder = Path.home()/'.config/imac-hub'
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    path = folder/'accounts.json'
    users = json.loads(path.read_text()) if path.exists() else {}
    name = input('Usuário local: ').strip()
    if not re.fullmatch('[A-Za-z0-9._-]{1,40}', name):
        raise SystemExit('Nome inválido')
    role = input('Perfil (admin ou reader): ').strip()
    password = getpass.getpass('Senha (14 a 256 caracteres): ')
    if password != getpass.getpass('Confirme: '):
        raise SystemExit('Senhas diferentes')
    users[name] = account(password,role)
    if not any(u['role']=='admin' for u in users.values()):
        raise SystemExit('É necessário manter um administrador')
    tmp = path.with_suffix('.tmp')
    with tmp.open('x') as f:
        json.dump(users,f)
    tmp.replace(path)
    print('Conta salva. Reinicie o Hub para aplicar.')
