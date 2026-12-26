# Sentinel Home

[English](README.en.md) · [Arquitetura](docs/architecture.md) · [Operação](docs/operations.md) · [Segurança](SECURITY.md)

Um painel local para investigar o que acontece em uma rede doméstica. O Sentinel Home reúne sinais de presença, autenticações e saúde de um servidor Debian. Um alerta pode virar um incidente com evidências, notas e decisão registrada.

![Visão geral no tema Pulso com cinco dispositivos fictícios e três incidentes](docs/pulso.png)

## Experimente sem conectar sua rede

Em uma cópia local, use Python 3.13 com SQLite e o comando OpenSSL disponível no terminal.

~~~sh
python3 -I -B demo.py
~~~

Abra o endereço HTTPS de loopback impresso pelo programa. A segunda linha mostra usuário e senha temporários. O certificado é autossinado e vale apenas para a demonstração local. Não instale esse certificado como autoridade de confiança. Encerre com Ctrl+C.

A demonstração gera uma base temporária com cinco dispositivos fictícios. Não inicia coletores. As amostras são estáticas e podem aparecer como desatualizadas após alguns minutos. Reinicie a demonstração para recomeçar.

## Investigue um alerta

1. Na **Linha do tempo**, filtre por alertas e abra o perfil de um dispositivo.
2. Compare as confirmações de presença com o histórico de IPs e os sinais de risco. Uma observação ARP isolada não confirma atividade.
3. Abra o incidente associado para revisar as evidências. Administradores podem anexar notas, resolver ou marcar falsos positivos.
4. Na **Central**, revise a cobertura do período antes de exportar os totais em CSV ou JSON.

| Linha do tempo · Matrix | Incidentes · Cyberpunk |
| --- | --- |
| ![Eventos sintéticos em ordem cronológica](docs/matrix.png) | ![Lista de casos fictícios com severidade](docs/cyberpunk.png) |

## Uso em um servidor

O [guia de operação](docs/operations.md) descreve a instalação inicial no Debian, HTTPS, permissões, backup e recuperação. Comece em loopback. O Hub oferece um resumo sem login à rede permitida. Mantenha-o fora da internet.

O inventário usa a tabela de vizinhos do servidor. Equipamentos sem contato com ele podem não aparecer. A análise estatística precisa de 7 a 14 dias observados e não bloqueia dispositivos. SSH, atividade do Jellyfin, Samba e Debian e SMART dependem de coletores opcionais.

## Desenvolvimento

~~~sh
python3 -B -m unittest -v
git config core.hooksPath .githooks
~~~

O hook exige Gitleaks 8.30.1. Para montar uma cópia revisável em um diretório novo, execute `python3 -I -B distribution.py ../sentinel-review`. Confira o conteúdo antes de distribuir. Use somente dados sintéticos em contribuições.

[Licença MIT](LICENSE) · Sentinel Home contributors
