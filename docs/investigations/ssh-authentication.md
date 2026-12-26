# Falhas de autenticação SSH

[English](ssh-authentication.en.md) · [Todos os casos](../architecture.md#investigações)

**Pergunta.** Se o contador mostra quatro falhas em cinco leituras consecutivas, quantas falhas o motor considera? A regra padrão `ssh` usa o total da janela móvel de cinco minutos. Somar leituras sobrepostas contaria os mesmos registros várias vezes.

| Segundo simulado | Falhas na janela | Resultado |
| --- | --- | --- |
| 0 a 4 | 4 em cada leitura | Nenhum incidente. |
| 6 | 5 | Abre o primeiro caso de severidade alta. O teste o descarta. |
| 7 e 8 | Sem leitura, depois 6 | A lacuna preserva o estado anterior. Continuar acima do limite não abre outro caso. |
| 9 | 0 | Registra a volta para baixo do limite. |
| 10 | 5 | Uma nova transição abre o segundo caso. |

**Decisão.** O contador confirma dois cruzamentos do limite. Por si só, ele não identifica uma conta, origem ou acesso bem-sucedido. Um cliente com credencial desatualizada também pode gerar esse padrão.

**Próximo passo.** Conferir no servidor, com autorização, se houve manutenção ou acesso aceito no intervalo. Registrar a conclusão antes de encerrar o caso. O descarte do teste serve para verificar quando a regra volta a disparar.

## Reproduzir o caso

Na raiz do projeto, use Python 3.13. O teste usa um banco em memória. A tabela resume as entradas do teste e o resultado no banco. O terminal mostra se o teste passou.

~~~sh
python3 -B -m unittest -v tests.test_correlation.Rules.test_ssh_no_double_count_and_rearm
~~~

[Cenário de teste](../../tests/test_correlation.py) · [Lógica de detecção](../../src/virgilio/correlation.py) · [Origem das observações](../../src/virgilio/monitor.py)
