# <img src="docs/farol.svg" width="36" height="36" align="absmiddle" alt=""> VIRGILIO

[English](README.en.md)

Criei o VIRGILIO para acompanhar minha rede de casa e o servidor Debian que roda no meu iMac. O projeto começou com um laboratório de segurança usando Wazuh.

Uso o painel para ver quais dispositivos apareceram na rede, investigar tentativas de login e acompanhar a saúde do servidor. Tudo roda localmente, com Python e SQLite.

![Visão geral do VIRGILIO com dados fictícios](docs/screenshots/pulso.png)

## Como testar

Com Python 3.13 e OpenSSL instalados, rode na raiz do projeto.

```sh
python3 -I -B demo/demo.py
```

O terminal mostra o endereço, o usuário e a senha temporária. A demo usa dados fictícios e um certificado local autossinado. Para encerrar, pressione Ctrl+C.

[Instalação no Debian](docs/operations.md) · [Arquitetura](docs/architecture.md) · [Segurança](docs/security.pt.md) · [Licença MIT](LICENSE)
