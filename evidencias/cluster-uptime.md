# Tempo de cluster ligado

Teto do desafio: **120 min** somando cluster interativo e job cluster. Fonte: eventos do cluster (`databricks clusters events`) e execuções do job (`databricks jobs list-runs`). Horários em UTC. Conta do pedido de início (CREATING/STARTING) até o TERMINATING/TERMINATED.

| # | Compute | Ligou (UTC) | Desligou (UTC) | Minutos | Observação |
|---|---|---|---|---|---|
| 1 | interativo | 30/11 15:05 | 30/11 15:41 | 35.7 | USER_REQUEST |
| 2 | job cluster | 30/11 15:50 | 30/11 16:01 | 10.7 | job run 442947667056611 SUCCESS |

**Total: 46.3 min de 120 min (39% do teto).**
