# Integridade de arquivos e queda de serviços

[English](file-integrity.en.md) · [Todos os casos](../architecture.md#investigações)

**Pergunta.** Duas alterações no mesmo segundo têm a mesma causa? O teste usa um arquivo temporário chamado `authorized_keys` e estados fictícios dos serviços. Nenhuma chave real é alterada.

| Segundo simulado | Estado | Resultado |
| --- | --- | --- |
| 1 | Arquivo ausente e Jellyfin indisponível | O monitor registra a referência inicial do arquivo e um serviço em falha. |
| 2 e 3 | Jellyfin volta e cai novamente | Ainda há apenas um serviço distinto em falha. |
| 4 | O arquivo aparece com texto de teste e o qBittorrent fica indisponível | A regra `keys` abre um caso crítico com uma evidência. A regra `services` abre outro de severidade alta com duas evidências. |

**Decisão.** Investigar os casos separadamente. A regra de integridade compara o estado anterior com o atual. Quando há leitura, usa SHA-256. Ausência ou acesso negado também são estados possíveis. O sinal não identifica o autor nem valida o conteúdo como uma chave SSH.

**Próximo passo.** Conferir a mudança com o responsável pela manutenção e uma referência confiável. Revisar a disponibilidade dos serviços por outra fonte. Uma manutenção planejada é uma explicação possível. Só vincular os casos se houver evidência adicional.

## Reproduzir o caso

Na raiz do projeto, use Python 3.13. O teste usa um banco em memória. A tabela resume as entradas do teste e o resultado no banco. O terminal mostra se o teste passou.

~~~sh
python3 -B -m unittest -v tests.test_correlation.Rules.test_services_and_keys
~~~

[Cenário de teste](../../tests/test_correlation.py) · [Lógica de detecção](../../src/virgilio/correlation.py) · [Origem das observações](../../src/virgilio/monitor.py)
