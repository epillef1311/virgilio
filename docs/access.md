# Acesso e permissões

[English](access.en.md)

## O que fica visível na rede

Use o Hub em uma rede privada de confiança. Qualquer dispositivo na faixa permitida pode abrir a página inicial e consultar estas rotas sem fazer login.

| Rota | Dados disponíveis |
| --- | --- |
| `/shares` | Nomes dos compartilhamentos configurados |
| `/status` | Métricas do servidor e disponibilidade dos serviços |
| `/sentinel` | Horários, contagens e resumo dos eventos recentes |

Para ocultar os nomes dos compartilhamentos, deixe `HUB_SHARES` vazio em `~/.config/imac-hub/hub.env` e reinicie o Hub. Cada serviço vinculado ao painel usa sua própria autenticação.

## Quem pode acessar o painel

Abra `/seguranca` e entre com uma conta local. A API exige uma sessão para consultar o inventário, o histórico e os incidentes. As sessões ficam em memória e terminam quando o Hub reinicia.

| Ação | Leitor (`reader`) | Administrador (`admin`) |
| --- | --- | --- |
| Consultar dispositivos, eventos e incidentes | Sim | Sim |
| Exportar relatórios agregados | Sim | Sim |
| Marcar as próprias notificações como lidas | Sim | Sim |
| Alterar dispositivos, regras e incidentes | Não | Sim |

Para criar uma conta, siga o [guia de instalação](operations.md#primeira-instalação).

## Dados locais

O banco SQLite fica em `~/.local/state/sentinel-home/events.db`. Restrinja o acesso à conta do sistema que executa o Hub. Os relatórios exportam apenas contagens, mas totais pequenos podem revelar hábitos de uso.

A soma de verificação detecta alterações acidentais no backup. Quem controla a conta do Hub pode alterar o arquivo e a soma. Mantenha uma cópia protegida fora do servidor e [teste a restauração](operations.md#conferir-uma-cópia).
