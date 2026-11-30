# ADR-001 — Região, pricing tier, tipo de VM e rede do workspace

- **Data:** 30/11/2026
- **Status:** aceito

## 1. Região: Brazil South

O Databricks está disponível em Brazil South (`az provider show -n Microsoft.Databricks`), e a cota de vCPU da avaliação gratuita é a mesma nas regiões que consultei: **4 vCPU no total regional e 4 por família** (Brazil South, Central US e East US 2, todas com uso 0). Diferente do Desafio 2, em que o Azure SQL foi recusado em Brazil South, aqui nada empurrou para fora do Brasil. Mantive a região da série e os dados sintéticos do "ERP" ficam no Brasil.

## 2. Pricing tier: Premium (o Trial foi recusado)

A ideia era o tier **Trial (Premium - 14-Days Free DBUs)**, SKU `trial` no ARM. O Microsoft Learn avisa que o trial do Databricks pede assinatura que **não** seja Free Trial, e mandaria converter para pagamento conforme o uso, tirar o limite de gastos e pedir mais cota. Isso está fora de questão.

Testei mesmo assim, porque o `validate` e o `what-if` passaram. O deploy real foi recusado:

```
TrialSkuNotSupportedForSubscriptionType: Trial workspace creation is not supported for
Azure Free Trial and Azure for Students subscription types.
```

([evidencias/03-tentativa-trial.txt](../../evidencias/03-tentativa-trial.txt))

Fui para o plano B do prompt: **Premium**. O mesmo template com `pricingTier = premium` foi aceito. O Premium é necessário de qualquer jeito: Unity Catalog e o Databricks Assistant não existem no Standard.

**Consequência:** as DBUs são cobradas (saem do crédito da avaliação, com o limite de gastos ligado). Isso tornou o teto de 2 horas de cluster ainda mais importante. Estimativa em [docs/custos.md](../custos.md).

## 3. Tipo de VM: Standard_D4ds_v4 (4 vCPU, 16 GiB)

- A cota de 4 vCPU deixa espaço para **um** nó de 4 vCPU. Single Node usa só o driver, então cabe.
- `Standard_DS3_v2`, o nó "clássico" de exemplo do Databricks, **não é oferecido** em Brazil South para esta assinatura (`az vm list-skus` volta vazio), nem o `Standard_D4s_v3`.
- `Standard_D4ds_v4` e `Standard_D4d_v4` estão liberados, sem restrição. Fiquei com o `D4ds_v4` (família `standardDDSv4Family`, cota 0/4).
- A lista de tipos de nó do workspace (`databricks clusters list-node-types`) foi conferida depois da criação; ver ADR-002.

O job cluster do CD usa o mesmo tipo. Como cada job cluster é um nó de 4 vCPU, **o cluster interativo e o job cluster não podem estar ligados ao mesmo tempo** (estouraria a cota). O roteiro sempre desliga um antes de ligar o outro.

## 4. Rede: sem secure cluster connectivity, para não ter NAT gateway

O Learn é explícito: com secure cluster connectivity (SCC, o padrão `enableNoPublicIp = true`) no VNet gerenciado, *"Azure Databricks automatically creates a NAT gateway ... This NAT gateway incurs additional cost"*. O NAT gateway cobra por hora desde a criação do workspace até a exclusão, com ou sem cluster ligado.

Escolhi `enableNoPublicIp = false`:

| | SCC ligado (padrão) | SCC desligado (escolhido) |
|---|---|---|
| NAT gateway no grupo gerenciado | sim, cobrado por hora o tempo todo | não |
| IP público | do NAT, o tempo todo | um por nó, só enquanto o cluster está ligado |
| Portas abertas no VNet | nenhuma | nenhuma de entrada; o NSG gerenciado só libera o que o Databricks precisa |
| Suporte | recomendado | ainda suportado; o Learn avisa que SCC vai virar obrigatório numa versão futura, sem data |

Depois do deploy, conferi o grupo gerenciado: só `workers-vnet`, `workers-sg`, a conta de armazenamento do DBFS (LRS), a identidade gerenciada e o access connector do Unity Catalog. **Nenhum NAT gateway** ([evidencias/03-grupo-gerenciado.txt](../../evidencias/03-grupo-gerenciado.txt)).

Num ambiente de verdade, com dado real, eu ligaria o SCC: o custo do NAT é pequeno perto do benefício de nenhum nó ter IP público. Aqui, com dado sintético e workspace de vida curta, o barato venceu.

## 5. Outros ajustes do template

- `storageAccountSkuName = Standard_LRS` no DBFS raiz (o padrão é geo-redundante, desnecessário num laboratório).
- `defaultCatalog.initialType = UnityCatalog`: o workspace nasce com catálogo do Unity Catalog, sem depender de Hive metastore.
- `computeMode = Hybrid` (workspace clássico). O modo `Serverless` existe na API `2026-01-01`, mas o desafio pede cluster e job cluster Single Node, que só existem no clássico.
