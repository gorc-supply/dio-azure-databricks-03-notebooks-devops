# Nomenclatura e tags (Desafio 3)

Mesmo padrão da série ([Desafio 1](https://github.com/gorc-supply/dio-azure-databricks-01-adf-custos/blob/main/docs/nomenclatura.md), [Desafio 2](https://github.com/gorc-supply/dio-azure-databricks-02-adf-redundancia/blob/main/docs/nomenclatura.md)):

```
<tipo>-<projeto>-<ambiente>-<região>-<sequencial>
```

com `projeto = dio-dbx`, `ambiente = dev`, `região = brs` (Brazil South) e `sequencial = 003` (número do desafio).

## Azure

| Recurso | Tipo ARM | Nome |
|---|---|---|
| Grupo de recursos | `Microsoft.Resources/resourceGroups` | `rg-dio-dbx-dev-brs-003` |
| Workspace Databricks | `Microsoft.Databricks/workspaces` | `dbw-dio-dbx-dev-brs-003` |
| Grupo gerenciado (criado pelo Databricks) | `Microsoft.Resources/resourceGroups` | `rg-dio-dbx-dev-brs-003-dbw-managed` |
| Budget do grupo | `Microsoft.Consumption/budgets` | `budget-dio-dbx-dev-brs-003` |
| Budget da assinatura (permanente, não mexo) | `Microsoft.Consumption/budgets` | `budget-dio-dbx-sub-glb-000` |

O nome do workspace segue o que o [Desafio 2 reservou](https://github.com/gorc-supply/dio-azure-databricks-02-adf-redundancia/blob/main/docs/nomenclatura.md#nomes-reservados-para-os-próximos-desafios) (`dbw-...`), com o sufixo do desafio em que nasceu.

## Databricks

| Objeto | Nome | Regra |
|---|---|---|
| Catálogo | padrão do workspace (`dbw_dio_dbx_dev_brs_003`) | nasce com o workspace (`defaultCatalog = UnityCatalog`) |
| Schema | `almoxarifado` | um schema por domínio de negócio |
| Volume | `arquivos` | arquivos brutos importados (`/bronze/<tabela>.txt`) |
| Tabelas | `bronze_<tabela>`, `silver_<tabela>`, `gold_<análise>` | a camada é prefixo, para as três ficarem juntas no Catalog Explorer |
| Notebooks | `NN_nome` (`00_config` … `99_orquestracao`) | número = ordem de execução; `0x` são etapas, `99` é o orquestrador |
| Cluster interativo | `cl-dio-dbx-dev-003-single` | Single Node, auto-terminação 10 min |
| Job (bundle) | `dio-desafio-03-orquestracao` | definido em `databricks.yml` |
| Service principal do CI/CD | `sp-dio-dbx-cicd-003` | OAuth M2M, sem PAT |

## Azure DevOps

| Objeto | Nome |
|---|---|
| Organização | criada por mim no navegador (ver PENDENCIAS.md) |
| Projeto | `dio-databricks` |
| Repositório | `dio-databricks` |
| Pipeline | `dio-databricks-ci-cd` |
| Variable group | `vg-databricks-dev` |
| Pool do agente | `Default` (agente self-hosted `agente-pc-dio`) |

## Tags obrigatórias

| Tag | Valor |
|---|---|
| `projeto` | `dio-azure-databricks` |
| `ambiente` | `dev` |
| `dono` | `gorc-supply` |
| `centro-de-custo` | `cc-estudos-dados` |
| `desafio` | `03` |
| `criado-via` | `bicep` |
| `expira-em` | `2026-11-30` |

As tags vão no grupo e no workspace. Os clusters levam `desafio = 03` em `custom_tags`, que o Databricks propaga para as VMs e discos no grupo gerenciado: é isso que permite filtrar o custo de compute pela tag na Análise de Custos.
