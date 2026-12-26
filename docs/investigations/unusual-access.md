# Presença fora do horário habitual

[English](unusual-access.en.md) · [Todos os casos](../architecture.md#investigações)

**Pergunta.** Um horário incomum deve mudar a confiança de um dispositivo? O teste começa com um dispositivo em revisão e usa confirmações sintéticas de presença, sem simular autenticações.

| Período em UTC | Observação | Resultado |
| --- | --- | --- |
| Dias 1 a 8 | Presença confirmada à meia-noite | O perfil acumula oito dias de histórico. |
| Dia 9, 10h | Nenhuma presença anterior entre 9h e 11h | O desvio acrescenta 30 pontos. A confiança permanece em revisão. |
| Após análise simulada | O teste abre um caso manual ligado ao evento e o descarta | O sinal deixa de contribuir. A pontuação volta a zero. |

**Decisão.** Interpretar o sinal como mudança de rotina. A regra compara a hora observada e as duas horas vizinhas com pelo menos sete dias anteriores dentro de 14 dias. Uma mudança de turno pode explicar o horário. A presença na rede não comprova login.

**Próximo passo.** Verificar cobertura da coleta e fuso horário antes de consultar o responsável. Registrar a justificativa do descarte. Uma pontuação indisponível por falta de histórico ou de coleta válida tem significado diferente de zero.

## Reproduzir o caso

Na raiz do projeto, use Python 3.13. O teste usa um banco em memória. A tabela resume as entradas do teste e o resultado no banco. O terminal mostra se o teste passou.

~~~sh
python3 -B -m unittest -v tests.test_behavior.BehaviorTests.test_device_learning
~~~

[Cenário de teste](../../tests/test_behavior.py) · [Lógica de detecção](../../src/virgilio/behavior.py) · [Origem das observações](../../src/virgilio/presence.py)
