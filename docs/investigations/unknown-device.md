# Dispositivos fora do inventário

[English](unknown-device.en.md) · [Todos os casos](../architecture.md#investigações)

**Pergunta.** Por que o quarto endereço observado abre o primeiro incidente? A regra `network` exige três endereços distintos em revisão nos últimos 300 segundos. O instante exato do início da janela fica de fora.

| Segundo simulado | Observação | Evidência |
| --- | --- | --- |
| 1 e 2 | A aparece e se repete | Uma transição. |
| 301 | B e C aparecem | A já saiu da janela. Restam dois sinais. |
| 302 | D aparece | B, C e D abrem um caso de severidade média. |
| 303 e 304 | E aparece e se repete | Quatro evidências no mesmo caso. A repetição não duplica o vínculo. |

**Decisão.** Manter os dispositivos em revisão. Um endereço novo pode representar um visitante ou um dispositivo conhecido com endereço aleatório. A contagem de endereços não determina o número de pessoas.

**Próximo passo.** Comparar horários e nomes disponíveis com o inventário autorizado. Confirmar a identidade por outra fonte antes de alterar a confiança. O teste também verifica que o endereço de B fica fora do resumo público.

## Reproduzir o caso

Na raiz do projeto, use Python 3.13. O teste usa um banco em memória. A tabela resume as entradas do teste e o resultado no banco. O terminal mostra se o teste passou.

~~~sh
python3 -B -m unittest -v tests.test_correlation.Rules.test_distinct_window_and_followup
~~~

[Cenário de teste](../../tests/test_correlation.py) · [Lógica de detecção](../../src/virgilio/correlation.py) · [Origem das observações](../../src/virgilio/monitor.py)
