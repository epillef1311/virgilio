# Arquitetura

[English](architecture.en.md)

~~~mermaid
flowchart LR
    N[Cache de vizinhos] --> C[Coletor]
    S[Métricas do sistema] --> C
    J[Leitores isolados opcionais] --> R[Contagens locais]
    R --> C
    C --> D[(Banco SQLite privado)]
    C --> A[Campos fixos do resumo]
    A --> H[Painel da rede local]
    D --> P[API autenticada]
    P --> U[Painel de investigação]
    D --> B[Temporizador de backup local]
~~~

~~~mermaid
sequenceDiagram
    participant C as Coletor
    participant D as SQLite
    participant U as Analista
    C->>D: Registrar a mudança e avaliar as regras
    U->>D: Consultar a linha do tempo pela API autenticada
    U->>D: Vincular o identificador e o horário do evento ao incidente
    D-->>U: Retornar a evidência salva e a revisão
    U->>D: Resolver ou descartar com a revisão esperada
~~~

## Componentes

- src/server.py serve o Hub e uma lista explícita de recursos da interface. Os dados de investigação passam por src/virgilio/access.py. As sessões ficam em memória.
- src/virgilio/runtime.py publica a coleta local. A análise e os relatórios usam transações separadas. A interface de investigação consulta o SQLite pela API autenticada.
- src/virgilio/behavior.py compara medianas por hora UTC. Apenas presença confirmada alimenta o perfil. Sinais associados a casos descartados deixam de contribuir para o risco.
- src/virgilio/investigation.py reúne eventos, presença e decisões sem copiar o histórico. A associação de casos ao perfil exige evidência vinculada.
- O navegador exporta oito totais com nomes fixos. A prévia inclui contexto adicional que não integra o arquivo.
- scripts/maintenance.py executa operações locais. O processo web não oferece uma rota de restauração.

## Limites de acesso

Na rede permitida, o resumo mostra contagens e horários. A consulta aos registros detalhados exige autenticação na API. O coletor recebe resumos opcionais de serviços separados. Os backups usam a conta do Hub. A demonstração cria um banco temporário e nunca inicia o coletor de produção.

## Estrutura da v1.1

| Pasta | Conteúdo |
| --- | --- |
| src/virgilio | Coleta, armazenamento, análise e API |
| frontend | Páginas, scripts e estilos |
| deploy/systemd | Unidades do Hub e dos coletores |
| config | Exemplo de configuração sem dados reais |
| scripts | Instalação, contas, recuperação e distribuição |
| tests | Testes com bancos temporários |
| demo | Ambiente local com dados sintéticos |

### Outros temas

![Linha do tempo no tema Matrix](screenshots/matrix.png)
![Incidentes no tema Cyberpunk](screenshots/cyberpunk.png)
