# Política de segurança

[English](../SECURITY.md)

VIRGILIO é o novo nome do Sentinel Home. A versão atual é a 1.1. Também aceitamos relatos de segurança sobre o Sentinel Home 1.0.x. As versões de desenvolvimento anteriores não têm uma linha de manutenção própria.

## Como enviar um relato privado

No repositório oficial, use **Security → Report a vulnerability** quando a opção estiver disponível. Se ela não aparecer, solicite um canal privado sem publicar detalhes técnicos. Informe a versão, o componente afetado, o impacto e um exemplo mínimo com dados fictícios.

Nunca anexe configurações reais, cópias do banco, tokens, certificados, registros do sistema ou capturas privadas a discussões públicas.

## Limites de acesso

Use uma rede privada de confiança. Clientes da rede permitida podem abrir a página inicial e consultar `/shares`, `/status` e `/sentinel` sem entrar na conta. Essas páginas podem revelar nomes de compartilhamentos, horários, estado dos serviços e contagens de atividade. Deixe `HUB_SHARES` vazio se quiser preservar os nomes. Os serviços vinculados têm suas próprias conexões e formas de autenticação.

As APIs de investigação exigem uma sessão. Administradores gerenciam dispositivos, regras e incidentes. Leitores podem marcar as próprias notificações como lidas. Ambos os perfis podem consultar o inventário privado e baixar relatórios agregados. Mesmo contagens pequenas podem revelar hábitos de uso.

Restrinja o acesso à conta do servidor a operadores de confiança. A soma de verificação do backup detecta alterações acidentais. Quem controla a conta pode modificar tanto o arquivo quanto a soma. Mantenha uma cópia independente e protegida fora do servidor. Nunca inclua backups ou certificados de produção em contribuições.
