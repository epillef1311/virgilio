# <img src="docs/farol.svg" width="36" height="36" align="absmiddle" alt=""> VIRGILIO

[English](README.en.md)

Criei o VIRGILIO para monitorar minha rede de casa e o servidor Debian que roda no meu iMac. A ideia surgiu de um laboratório de segurança que montei com o Wazuh.

Escrevi um coletor em Python que registra a presença de dispositivos, tentativas de login e métricas do servidor em um banco SQLite. No painel, consigo abrir um incidente e ver qual evento deu origem a ele. Tudo roda localmente.

![Visão geral do VIRGILIO com dados fictícios](docs/screenshots/pulso.png)

[Como investigo falhas SSH](docs/investigations/ssh-authentication.md) · [Os quatro casos](docs/architecture.md#investigações) · [Modelo de ameaças](docs/threat-model.md)

## Como testar

Com Python 3.13 e OpenSSL instalados, rode na raiz do projeto.

```sh
python3 -I -B demo/demo.py
```

Abra o endereço HTTPS que aparece no terminal e entre com o usuário `demo` e a senha temporária. A demonstração usa um certificado autossinado e dados fictícios. Ela roda no seu computador sem monitorar sua rede.

Abra **Laboratório**, selecione **Falhas SSH** e clique em **Iniciar coleta**. Avance pelas leituras, investigue o incidente e justifique sua decisão. O exercício roda em memória. Para encerrar a demo, pressione `Ctrl+C` no terminal.

[Como funciona o laboratório](docs/architecture.md#laboratório-de-incidentes)

[Instalação no Debian](docs/operations.md) · [Arquitetura](docs/architecture.md) · [Acesso e permissões](docs/access.md) · [Licença MIT](LICENSE)
