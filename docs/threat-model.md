# Modelo de ameaças do VIRGILIO

[English](threat-model.en.md) · [Arquitetura](architecture.md) · [Acesso e permissões](access.md)

## O que precisa ser protegido

Considerei uma instalação Debian em uma rede privada. Um dispositivo nessa rede pode consultar o resumo sem autenticação. Um leitor pode investigar incidentes. Um administrador pode alterar regras e registrar decisões. A conta do sistema que executa o Hub tem acesso direto aos dados. São quatro níveis de acesso diferentes.

Os ativos prioritários são as sessões e credenciais, o inventário e os horários de presença, a integridade das evidências e a capacidade de recuperar o histórico. O modelo pressupõe que o operador do Debian controla o host e verifica o certificado. A demonstração usa um banco temporário separado.

## Onde muda a confiança

~~~mermaid
flowchart LR
  A[Cliente na rede permitida] -->|HTTPS| H[Hub]
  H -->|Sem login| S[Resumo e métricas]
  H -->|Sessão e perfil| P[API de investigação]
  P <--> D[(SQLite privado)]
  J[Journal e discos] --> R[Leitores opcionais isolados]
  R -->|Relatórios locais| C[Coleta do Hub]
  C --> D
  C --> S
  D -->|Cópia local| B[Backup sob a conta do Hub]
~~~

1. **Rede → Hub.** A rede permitida delimita quem pode se conectar. A sessão identifica quem pode consultar dados detalhados.
2. **Leitores → coleta.** O Hub recebe relatórios limitados. Uma lacuna de leitura precisa continuar distinguível de uma contagem zero.
3. **Aplicação → sistema de arquivos.** O processo web e a manutenção local compartilham a conta do Hub. A restauração só existe na linha de comando. Uma cópia no mesmo host compartilha os riscos desse host.

## Análise STRIDE

Usei as [categorias STRIDE da Microsoft](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats) para organizar as situações abaixo. Os controles correspondem ao código atual. A última coluna indica o limite de cada controle.

| Categoria | Cenário | Controle e evidência | Risco residual |
| --- | --- | --- | --- |
| S · Falsificação de identidade | Alguém reutiliza uma sessão de administrador. | [Sessão em memória](../src/virgilio/access.py) com expiração em 30 minutos e cookie Secure, HttpOnly e SameSite Strict. | Um cliente comprometido pode agir enquanto a sessão for válida. |
| T · Adulteração | Dois analistas atualizam o mesmo incidente a partir de versões diferentes. | [Revisão e vínculo de evidência](../src/virgilio/incidents.py) pelo identificador e instante do evento. | A conta do sistema ainda pode escrever no banco diretamente. |
| R · Repúdio | Um operador contesta o descarte de um caso. | O [histórico do incidente](../src/virgilio/incidents.py) registra ator, ação, horário e revisão. | Contas compartilhadas enfraquecem a atribuição. O registro local pode ser alterado por quem controla o host. |
| I · Divulgação | Um cliente da rede tenta identificar dispositivos pelo resumo. | [Campos públicos selecionados](../src/server.py) e [teste de exclusão de texto privado](../tests/test_release.py). | Contagens e horários revelam padrões. Nomes configurados em `/shares` também ficam visíveis. |
| D · Indisponibilidade | Muitas tentativas de login consomem recursos. | [Limite por IP](../src/virgilio/access.py) de seis tentativas em 60 segundos, com reinício do contador após sucesso. | Clientes atrás do mesmo IP compartilham o limite. A proteção é local e restrita ao login. |
| E · Elevação de privilégio | Um leitor tenta editar regras ou dispositivos. | [Autorização no servidor](../src/virgilio/access.py), validação de origem e token CSRF nas operações autenticadas de escrita. | Uma sessão administrativa comprometida já possui essas permissões. |

## Como verificar

Na raiz do projeto, execute os testes com Python 3.13. Eles usam dados descartáveis.

~~~sh
python3 -B -m unittest -v tests.test_access tests.test_incidents tests.test_release.PublicTests.test_summary_drops_private_text tests.test_maintenance.RecoveryTests.test_corrupt_or_incomplete
~~~

Os testes cobrem sessão, autorização, ciclo dos incidentes, filtragem do resumo e rejeição de cópias inválidas. Não simulam comprometimento do host nem medem a capacidade sob carga.

**Prioridade operacional.** Uma falha no host pode atingir o banco e sua cópia local ao mesmo tempo. Mantenha uma cópia independente e [ensaie a restauração](operations.md#conferir-uma-cópia). Para reduzir a exposição na rede, revise os campos públicos e mantenha `HUB_SHARES` vazio quando os nomes forem privados.
