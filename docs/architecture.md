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
    participant P as API autenticada
    participant U as Analista
    C->>D: Gravar a transição e correlacionar na mesma transação
    U->>P: Consultar incidente
    P->>D: Ler evidências e revisão
    D-->>P: Retornar registro atual
    P-->>U: Mostrar histórico do incidente
    U->>P: Enviar decisão e revisão esperada
    P->>D: Conferir revisão e registrar ação
~~~

## Laboratório de incidentes

Inicie a [demo local](../README.md#como-testar) e abra **Laboratório**. O painel começa com casos preparados. No laboratório, as observações sintéticas passam pela [lógica de coleta](../src/virgilio/monitor.py) ou pelo [módulo de comportamento](../src/virgilio/behavior.py). O exercício usa as regras padrão mesmo se você alterar as configurações em outra tela da demo.

| Cenário | O que observar |
| --- | --- |
| Falhas SSH | Quatro falhas, uma lacuna e cinco falhas. A falta de leitura não zera o contador. |
| Dispositivos | O primeiro endereço expira antes que três outros sinais distintos abram um caso. |
| Integridade | O monitor calcula o hash de dados fictícios em memória. Nenhuma chave SSH é lida ou modificada. |
| Serviços | Leituras repetidas do mesmo serviço indisponível contam uma vez. A queda do segundo dispara a regra. |
| Presença incomum | Após oito dias de presença confirmada, a rotina muda. Abra o caso manualmente e compare o efeito de descartar e resolver sobre a pontuação. |

Cada avanço envia o cenário e a etapa ao servidor autenticado da demo. O [laboratório](../demo/lab.py) reproduz a sequência até aquele ponto em um banco SQLite novo em memória. O motor de incidentes processa a investigação e o encerramento. Use somente justificativas fictícias. A tela guarda o último resultado até você reiniciar, trocar o cenário, sair ou recarregar. As decisões ficam fora do painel principal. O Hub instalado não inclui a rota nem os arquivos do laboratório.

Na raiz do projeto, execute `python3 -B -m unittest -v tests.test_lab` para conferir isolamento, autenticação e resultados das detecções.

## Investigações

A demonstração abre casos fictícios diretamente para explorar a interface. Os testes abaixo exercitam a lógica de detecção com entradas simuladas e armazenamento descartável. Cada estudo inclui uma linha do tempo, uma decisão e um comando para reproduzir o resultado.

- [Falhas de autenticação SSH](investigations/ssh-authentication.md)
- [Dispositivos fora do inventário](investigations/unknown-device.md)
- [Integridade de arquivos e queda de serviços](investigations/file-integrity.md)
- [Presença fora do horário habitual](investigations/unusual-access.md)

## Da observação ao incidente

A [coleta](../src/virgilio/monitor.py) compara cada observação com o [estado salvo](../src/virgilio/storage.py). Uma transição pode gerar um evento. O [motor de correlação](../src/virgilio/correlation.py) avalia as evidências ainda sem vínculo para cada regra ativa. Ao atingir o limite, abre um caso. Se já houver um caso ativo para a regra, anexa as novas evidências. Em caso de erro na gravação, a transação é revertida.

| Regra padrão | Condição de abertura | Severidade |
| --- | --- | --- |
| network | 3 dispositivos distintos em revisão em 5 minutos | Média |
| services | 2 serviços distintos passam a indisponíveis em 5 minutos | Alta |
| ssh | O contador móvel atinge 5 falhas em 5 minutos | Alta |
| keys | Uma mudança no estado observado de `authorized_keys` | Crítica |

Administradores podem ajustar as regras. A [análise de comportamento](../src/virgilio/behavior.py) roda separadamente. A pontuação de risco nunca altera a confiança de forma automática. O [modelo de ameaças](threat-model.md) detalha os limites de acesso e os riscos residuais.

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
