# Operação

[English](operations.en.md)

## Primeira instalação

Use uma conta sem privilégios de administrador no Debian com systemd, Python 3.13 com SQLite, OpenSSL, iproute2 e acesso a `/srv`. O instalador recusa instalações existentes. Ele cria a configuração privada, a conta de administrador local, um certificado autossinado válido por um ano e instala o código e as unidades de usuário. Você inicia os serviços depois.

Identifique a interface de rede com `ip -br link` e substitua `eth0` pelo nome encontrado. Para testar apenas no próprio servidor, execute os comandos abaixo a partir da raiz do projeto.

Para usar uma rede local confiável, inclua `--host` com o IPv4 do servidor e `--network` com a menor faixa necessária no comando de instalação. O certificado vale apenas para o IP informado.

~~~sh
python3 -B -m unittest -v
python3 -I -B scripts/install.py --interface eth0
cd ~/.local/share/imac-hub
python3 -I -B scripts/maintenance.py preflight
systemctl --user daemon-reload
systemctl --user enable --now imac-hub.service
systemctl --user status imac-hub.service
~~~

No servidor, abra <https://127.0.0.1:8787/seguranca>. Se usou `--host`, substitua `127.0.0.1` pelo IP escolhido. Confira o certificado localmente antes de confiar nele e planeje a renovação antes do vencimento. Mantenha a chave privada em segredo e evite expor a porta à internet.

A pasta `~/.config/imac-hub` contém `hub.env`, `accounts.json`, `cert.pem` e `key.pem`. Use permissões `0700` nas pastas privadas e `0600` nos arquivos. Os dados ficam em `~/.local/state/sentinel-home`. Para criar outra conta, execute `python3 -I -B scripts/accounts.py` na pasta de instalação e reinicie o serviço. Isso encerra as sessões abertas.

## Coletores opcionais

A instalação básica mantém o Hub sem acesso direto ao journal do sistema e aos discos. Fontes sem configuração podem aparecer como indisponíveis.

Antes de ativar as unidades de SSH, atividade dos serviços ou SMART, peça ao administrador que confira os caminhos, os grupos, o formato local dos registros e a lista de discos permitidos. Mantenha os scripts sob controle do administrador. Os leitores do journal compartilham apenas contagens locais com um grupo dedicado.

## Backup e recuperação

Depois da primeira coleta bem-sucedida, crie uma cópia e liste os arquivos disponíveis.

~~~sh
cd ~/.local/share/imac-hub
systemctl --user start sentinel-backup.service
python3 -I -B scripts/maintenance.py list
~~~

O backup inclui apenas o banco de dados. Guarde o código, as credenciais, as unidades e a configuração em local protegido, separadamente.

### Conferir uma cópia

Na pasta de instalação, defina a variável `SNAP` com o caminho de uma cópia confiável da lista. Confira a integridade e teste a restauração em uma pasta temporária privada. Proteja a cópia de teste e remova-a após a revisão.

~~~sh
python3 -I -B scripts/maintenance.py verify "$SNAP"
trial=$(mktemp -d)
python3 -I -B scripts/maintenance.py restore "$SNAP" "$trial/check"
~~~

### Agendar backups diários

Depois de validar a cópia, ative o temporizador.

~~~sh
systemctl --user enable --now sentinel-backup.timer
systemctl --user list-timers sentinel-backup.timer
~~~

Para executar os backups sem uma sessão aberta, o gerenciador de serviços do usuário precisa permanecer ativo. Confira com `loginctl show-user "$USER" -p Linger`. O backup começa às 03:15 UTC, com atraso aleatório de até cinco minutos. O sistema mantém uma cópia para cada um dos últimos sete dias com backup bem-sucedido, considerando a data UTC.

### Recuperar a instalação ativa

**A recuperação substitui o estado atual. Alterações posteriores ao backup deixam de aparecer no painel.** Com autorização, interrompa as edições e execute `python3 -I -B scripts/maintenance.py recover "$SNAP" --stop-hub`.

O estado anterior fica em `~/.local/state/recovery-*/previous`. Se o Hub falhar ao iniciar ou não gerar duas amostras novas, o comando tenta reverter a troca. Em caso de interrupção, mantenha o serviço parado, preserve as duas pastas e restaure a pasta completa escolhida como `sentinel-home`. Nunca misture arquivos auxiliares do SQLite de cópias diferentes. Confira o HTTPS, a coleta e o próximo backup.

## Retenção

O sistema mantém as amostras de saúde por 24 horas. As comparações de comportamento usam até 14 dias de dados e os relatórios abrangem até 28 dias. Eventos, registros de presença e incidentes encerrados ficam disponíveis por 30 dias. A auditoria de dispositivos expira após 90 dias. Incidentes ativos e dispositivos cadastrados permanecem no banco. Backups e pastas de reversão podem conter dados mais antigos.

## Atualização a partir da v1.0

VIRGILIO é o novo nome do Sentinel Home. A v1.1 mantém os nomes das
unidades e os diretórios de dados da v1.0. Não use o instalador inicial
para atualizar uma instalação existente. Preserve o estado e os backups.
Substitua o código e as unidades do Hub e do backup em conjunto, pois
os executáveis agora ficam em `src/` e `scripts/`.

## Desenvolvimento

Na raiz do projeto, execute `python3 -B -m unittest -v`. Instale o Gitleaks e ative a verificação antes de cada commit com `git config core.hooksPath .githooks`. Para gerar uma cópia limpa para revisão, execute `python3 -I -B scripts/distribution.py ../virgilio-review`.
