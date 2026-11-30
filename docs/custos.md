# Custos

<!-- ATUALIZAR: trocar a estimativa pelo valor real da Análise de Custo (no dia seguinte; ver PENDENCIAS.md) -->

## Regras que segui

- **Cluster Single Node**, `Standard_D4ds_v4` (a menor VM suportada que cabe na cota de 4 vCPU), sem autoscaling, sem GPU, sem Photon, com auto-terminação em 10 min.
- **Desligamento explícito** ao fim de cada bloco de trabalho, sem esperar a auto-terminação.
- **Teto de 2 horas** de cluster no dia, somando o interativo e o job cluster ([evidencias/cluster-uptime.md](../evidencias/cluster-uptime.md)).
- **Sem** SQL warehouse, Model Serving, Vector Search, DLT, cluster multinó, pool de instâncias, agente hospedado pago e itens do Marketplace.
- **Rede sem NAT gateway**: sem secure cluster connectivity, o workspace não cobra nada por hora enquanto não há cluster ([ADR-001](decisions/ADR-001-regiao-tier-vm-rede.md)).
- **Orçamento de R$ 30** no grupo de recursos, com alertas em 50/80/100%, além do orçamento permanente da assinatura (R$ 25/mês).
- **Limpeza no mesmo dia.**

## Tempo de cluster

| Compute | Ligado | Minutos |
|---|---|---|
| Cluster interativo `cl-dio-dbx-dev-003-single` | 15:05 → 15:41 UTC | 35,7 |
| Job cluster do bundle (run 9 do pipeline) | 15:50 → 16:01 UTC | 10,7 |
| **Total** | | **46,3 de 120 (39%)** |

O interativo ficou 6 minutos subindo (CREATING → RUNNING) antes de executar qualquer coisa. A Azure cobra a VM desde a criação, por isso o uptime conta desde o pedido de criação e não desde o RUNNING.

## Estimativa

Preços da [Azure Retail Prices API](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices) em BRL, Brazil South ([evidencias/precos-retail-api.txt](../evidencias/precos-retail-api.txt)). A taxa de **0,75 DBU/h** do `D4ds_v4` aparece na própria página do cluster (print 02).

| Item | Conta | R$ |
|---|---|---|
| VM `D4ds_v4`, interativo | 0,595 h × 1,9353 | 1,15 |
| DBU Premium All-purpose | 0,595 h × 0,75 DBU × 2,9567 | 1,32 |
| VM `D4ds_v4`, job cluster | 0,178 h × 1,9353 | 0,35 |
| DBU Premium Jobs Compute | 0,178 h × 0,75 DBU × 1,6128 | 0,22 |
| IP público do nó (sem SCC) | 0,77 h × 0,0269 | 0,02 |
| Discos do nó, storage do DBFS e do metastore, transações | estimado | < 0,20 |
| **Total estimado** | | **≈ R$ 3,25** |

O mesmo processamento custa quase metade no **job cluster**: a DBU de Jobs Compute sai por R$ 1,61 contra R$ 2,96 da All-purpose. Esse é o argumento para rodar o pipeline agendado como job e deixar o cluster interativo só para desenvolver.

O Genie Code (Assistant) não apareceu como item separado na estimativa. Se houver cobrança própria, ela aparece na análise de custo real.

Tudo sai do crédito da avaliação gratuita. O limite de gastos da assinatura continua ligado.

## Custo real (pendente)

A Análise de Custo tem atraso de até 24 h. A conferência fica para **01/12/2026**, no escopo da assinatura, com dois filtros:

1. **Tag `desafio = 03`**: pega o workspace (DBU) e o grupo de recursos.
2. **Grupos de recursos `rg-dio-dbx-dev-brs-003` e `rg-dio-dbx-dev-brs-003-dbw-managed`**: pega as VMs, os discos e o IP dos clusters. As tags customizadas do cluster chegam à VM com prefixo (`x_desafio = 03`, ver print 02), então o filtro só pela tag `desafio` deixaria a VM de fora.

O print da Análise de Custo e o valor real entram aqui e no README no lugar da estimativa.
