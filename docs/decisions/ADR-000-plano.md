# ADR-000 — Diagnóstico inicial e plano de execução

- **Data:** 30/11/2026
- **Status:** aceito

## Diagnóstico (fase 0)

| Item | Resultado |
|---|---|
| Azure CLI | 2.93.0, logado na `Azure subscription 1`, `state = Enabled` |
| Oferta | `quotaId = FreeTrial_2014-09-01`, `spendingLimit = On` |
| Budgets existentes | `budget-dio-dbx-sub-glb-000` (R$ 25, assinatura, permanente) e dois órfãos: `budget-dio-dbx-dev-brs-001` (R$ 10, Desafio 1) e `budget-dio-dbx-dev-brs-002` (R$ 15, Desafio 2) |
| Grupos de recursos | nenhum |
| Providers | `Microsoft.Compute`, `Microsoft.Databricks`, `Microsoft.Network`, `Microsoft.Storage` e `Microsoft.ManagedIdentity` **não estavam registrados**; registrei (gratuito). Sem o `Compute`, `az vm list-usage` volta vazio |
| Cota de vCPU | **4 vCPU** no total regional e 4 por família em Brazil South, Central US e East US 2; uso 0 |
| VMs de 4 vCPU em Brazil South | `Standard_DS3_v2` e `Standard_D4s_v3` indisponíveis para a assinatura; `Standard_D4ds_v4` e `Standard_D4d_v4` liberados |
| Databricks em Brazil South | disponível |
| Tier Trial do Databricks | Learn: exige assinatura que não seja Free Trial. Confirmado na prática: deploy recusado com `TrialSkuNotSupportedForSubscriptionType` |
| Rede | Learn: SCC no VNet gerenciado cria NAT gateway cobrado por hora; SCC ainda não é obrigatório |
| Azure DevOps | nenhuma organização na conta. **Projetos públicos foram descontinuados** (Learn, "Public projects are retired"); o paralelismo hospedado gratuito exige vincular uma assinatura de cobrança à organização, e o self-hosted gratuito (1 job) é concedido automaticamente |
| Ferramentas | `git` 2.56, `gh` 2.105 (logado como `gorc-supply`), Node 26. Instalados nesta sessão: Databricks CLI 1.28.0 (`winget`), Bicep 0.49.2 (`az bicep install`), extensões `azure-devops` 1.0.12 e `databricks` 1.3.2 do `az` |
| Python | 3.12.10 fora do PATH (o `python` do PATH é o alias da Microsoft Store), como no Desafio 2; venv do projeto em `tools/.venv` |
| Desafios 1 e 2 | lidos. Reaproveitados: nomenclatura e tags, `check-secrets.sh` (com padrões novos para PAT do Databricks, PAT do Azure DevOps e URL de workspace), automação de prints (`tools/screenshots/`), estrutura de ADRs e docs, gerador de dados com a mesma semente |

## Decisões tomadas a partir do diagnóstico

- [ADR-001](ADR-001-regiao-tier-vm-rede.md): Brazil South, Premium (Trial recusado), `Standard_D4ds_v4`, sem SCC para não ter NAT gateway.
- [ADR-002](ADR-002-decisoes-tecnicas.md): runtime, modo de acesso, catálogo, layout dos dados, métricas definidas sobre um extrato sem saldo de estoque, como os notebooks importam `src/`.
- [ADR-003](ADR-003-azure-devops.md): projeto privado, agente self-hosted, autenticação do pipeline por OAuth M2M de service principal.

## Plano

| Fase | Entrega |
|---|---|
| 0 | este ADR |
| 1 | repo, `.gitignore` (com `Prompt3.md`), `.env.example`, estrutura, ferramentas copiadas, remote `origin` |
| 2 | organização e projeto no Azure DevOps (você cria), Azure Repos, remote `azure`, push inicial |
| 3 | Bicep validado (`validate` + `what-if`), workspace, budget do grupo (R$ 30, alertas em 50/80/100%) |
| 4 | CLI autenticada, cluster Single Node, catálogo/schema/volume, importação (interface e CLI) |
| 5 | notebooks 00–04 e 99 executados; `pytest` |
| 6 | Databricks Assistant: 4 interações reais documentadas |
| 7 | Git folder, branch `feature/analises-gold`, commit, PR, merge |
| 8 | bundle, `azure-pipelines.yml`, agente; CI e CD verdes; job uma vez |
| 9 | exportações HTML/.ipynb e documentação |
| 10 | prints verificados, push nos dois remotes |
| 11 | limpeza e portfólio |
| 12 | relatório |

## Orçamento de cluster (teto: 2 horas somando tudo)

| Bloco | Cluster | Estimativa |
|---|---|---|
| Importação pela interface + criação de tabelas | interativo | 15 min |
| Execução dos notebooks 02, 03, 04 e 99 | interativo | 30 min |
| Assistant (4 interações) e prints dos notebooks | interativo | 30 min |
| Git folder (edição e commit não precisam de cluster) | — | 0 |
| Job do bundle, uma vez | job cluster | 15 min |
| Reserva | — | 30 min |

O cluster interativo tem auto-terminação de 10 minutos e é desligado explicitamente no fim de cada bloco. O controle fica em [evidencias/cluster-uptime.md](../../evidencias/cluster-uptime.md), com horários lidos dos eventos do cluster.
