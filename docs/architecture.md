# Arquitetura · Architecture

~~~mermaid
flowchart LR
    N[Neighbor cache] --> C[Collector]
    S[System metrics] --> C
    J[Optional isolated readers] --> R[Local counters]
    R --> C
    C --> D[(Private SQLite)]
    C --> A[Fixed summary fields]
    A --> H[LAN dashboard]
    D --> P[Authenticated API]
    P --> U[Investigation UI]
    D --> B[Local backup timer]
~~~

~~~mermaid
sequenceDiagram
    participant C as Collector
    participant D as SQLite
    participant U as Analyst
    C->>D: Store transition and evaluate rules
    U->>D: Read timeline through authenticated API
    U->>D: Attach event ID and timestamp to a case
    D-->>U: Return saved evidence and revision
    U->>D: Resolve or dismiss with expected revision
~~~

## Componentes

- server.py serve o Hub e uma lista explícita de recursos da interface. Os dados de investigação passam por sentinel/access.py. As sessões ficam em memória.
- sentinel/runtime.py publica a coleta local. A análise e os relatórios usam transações separadas. A interface de investigação consulta o SQLite pela API autenticada.
- sentinel/behavior.py compara medianas por hora UTC. Apenas presença confirmada alimenta o perfil. Sinais associados a casos descartados deixam de contribuir para o risco.
- sentinel/investigation.py reúne eventos, presença e decisões sem copiar o histórico. A associação de casos ao perfil exige evidência vinculada.
- O navegador exporta oito totais com nomes fixos. A prévia inclui contexto adicional que não integra o arquivo.
- maintenance.py executa operações locais. O processo web não oferece uma rota de restauração.

## Boundaries

Summary responses expose counts and time information on the allowed network. Detailed records stay behind the authenticated API. The collector reads optional summaries from separate services. Backups run under the Hub account. The demo creates a temporary data store and never starts the production collector.
