# Referências

Tudo o que decidi sobre SKU, rede, VM, CLI, bundles, Git folders, Assistant e Azure Pipelines foi conferido nestas páginas em 30/11/2026, não de memória.

## Trilhas e módulos do Microsoft Learn

| Módulo / trilha | O que acrescenta a este projeto |
|---|---|
| [Explore Azure Databricks](https://learn.microsoft.com/training/modules/explore-azure-databricks/) | provisionar o workspace e entender Unity Catalog, que é onde moram o volume e as tabelas daqui |
| [Use Apache Spark in Azure Databricks](https://learn.microsoft.com/training/modules/use-apache-spark-azure-databricks/) | cluster, notebooks, leitura de arquivos com Spark e visualização: a base dos notebooks 02 a 04 |
| [Perform data analysis with Azure Databricks](https://learn.microsoft.com/training/modules/perform-data-analysis-azure-databricks/) | análise exploratória em notebook colaborativo, o espírito do `04_analises_gold` |
| [Manage data with Delta Lake](https://learn.microsoft.com/training/modules/use-delta-lake-azure-databricks/) | ACID, schema enforcement e time travel: por que bronze/silver/gold são Delta e por que regravar é seguro |
| [Implement CI/CD workflows in Azure Databricks](https://learn.microsoft.com/training/modules/ci-cd-workflows-pipelines-azure-databricks/) | Git, testes unitários e de integração, ambientes e rollback: o desenho do `azure-pipelines.yml` |
| [Automate workloads with Azure Databricks Jobs](https://learn.microsoft.com/training/modules/automate-jobs-azure-databricks/) | jobs e integração com Azure DevOps: o job do bundle |
| [Build data pipelines with Delta Live Tables](https://learn.microsoft.com/training/modules/build-data-pipeline-with-delta-live-tables/) | próximo passo (não usado aqui por custo): pipelines declarativos com expectativas de qualidade |
| [Manage data privacy and governance with Azure Databricks](https://learn.microsoft.com/training/modules/manage-data-privacy-and-governance-with-azure-databricks/) | Unity Catalog, permissões e linhagem, para a parte de "possibilidades" |
| Trilha [Implement a data lakehouse analytics solution with Azure Databricks (DP-3011)](https://learn.microsoft.com/training/paths/data-engineer-azure-databricks/) | a sequência completa dos módulos acima |
| Trilha [Implement a data engineering solution with Azure Databricks](https://learn.microsoft.com/training/paths/azure-databricks-data-engineer/) | streaming, DLT, CI/CD, jobs e governança num nível acima |

## Documentação usada nas decisões

### Workspace, tier e rede
- [Sign up for Azure Databricks for free](https://learn.microsoft.com/azure/databricks/getting-started/free-trial): tier "Trial (Premium - 14-Days Free DBUs)" e o requisito de assinatura que não seja Free Trial
- [Create a workspace: requirements](https://learn.microsoft.com/azure/databricks/admin/workspace/#requirements)
- [Microsoft.Databricks/workspaces 2026-01-01 (Bicep)](https://learn.microsoft.com/azure/templates/microsoft.databricks/2026-01-01/workspaces?pivots=deployment-language-bicep): `enableNoPublicIp`, `storageAccountSkuName`, `defaultCatalog`, `computeMode`
- [Enable secure cluster connectivity](https://learn.microsoft.com/azure/databricks/security/network/classic/secure-cluster-connectivity): o NAT gateway criado no grupo gerenciado e o custo dele
- [What's coming: SCC will become mandatory](https://learn.microsoft.com/azure/databricks/release-notes/whats-coming)
- [Frequently asked questions for Azure NAT Gateway](https://learn.microsoft.com/azure/nat-gateway/faq)

### Compute, Unity Catalog e notebooks
- [Compute configuration reference](https://learn.microsoft.com/azure/databricks/compute/configure) (Single Node, access mode, auto-terminação)
- [What are Unity Catalog volumes?](https://learn.microsoft.com/azure/databricks/volumes/)
- [Export and import Databricks notebooks](https://learn.microsoft.com/azure/databricks/notebooks/notebook-export-import) (formatos source, HTML, IPython, DBC)
- [Orchestrate notebooks and modularize code](https://learn.microsoft.com/azure/databricks/notebooks/notebook-workflows) (`%run` × `dbutils.notebook.run`)
- [What is Delta Lake in Azure Databricks?](https://learn.microsoft.com/azure/databricks/delta/)

### IA no Databricks
- [DatabricksIQ-powered features](https://learn.microsoft.com/azure/databricks/databricksiq/): o Assistant vem habilitado por padrão
- [Partner-powered AI features](https://learn.microsoft.com/azure/databricks/databricks-ai/partner-powered): ligado por padrão; fora dos limites de dados dos EUA/UE (Brazil South), desligar exigiria processamento entre geografias

### Git folders, bundles e CI/CD
- [Connect your Git provider to Databricks: Azure DevOps Services](https://learn.microsoft.com/azure/databricks/repos/get-access-tokens-from-git-provider#azure-devops-services)
- [Configure Git integration for Git folders](https://learn.microsoft.com/azure/databricks/repos/repos-setup)
- [What are Declarative Automation Bundles?](https://learn.microsoft.com/azure/databricks/dev-tools/bundles/) (o novo nome dos Databricks Asset Bundles)
- [Bundle configuration](https://learn.microsoft.com/azure/databricks/dev-tools/bundles/settings) e [examples](https://learn.microsoft.com/azure/databricks/dev-tools/bundles/examples)
- [CI/CD on Azure Databricks](https://learn.microsoft.com/azure/databricks/dev-tools/ci-cd/)
- [Authenticate with Azure DevOps on Azure Databricks](https://learn.microsoft.com/azure/databricks/dev-tools/auth/auth-with-azure-devops)
- [Service principals for CI/CD](https://learn.microsoft.com/azure/databricks/dev-tools/auth/service-principals) e [OAuth M2M](https://learn.microsoft.com/azure/databricks/dev-tools/auth/oauth-m2m)

### Azure DevOps
- [Configure and pay for parallel jobs](https://learn.microsoft.com/azure/devops/pipelines/licensing/concurrent-jobs?view=azure-devops): free tier hospedado exige vincular cobrança; self-hosted gratuito é automático
- [Public projects are retired](https://learn.microsoft.com/azure/devops/organizations/projects/public-projects-retirement?view=azure-devops)
- [Self-hosted Windows agents](https://learn.microsoft.com/azure/devops/pipelines/agents/windows-agent?view=azure-devops): configuração desassistida, token OAuth no lugar do PAT, remoção
- [Microsoft-hosted agents](https://learn.microsoft.com/azure/devops/pipelines/agents/hosted?view=azure-devops)

### Preços
- [Azure Retail Prices API](https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices), consultada em BRL ([evidencias/precos-retail-api.txt](../evidencias/precos-retail-api.txt))
- [Azure Databricks pricing](https://azure.microsoft.com/pricing/details/databricks/)
