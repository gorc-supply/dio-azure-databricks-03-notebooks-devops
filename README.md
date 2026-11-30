# Notebooks versionados, Databricks Assistant e CI/CD com Azure DevOps

> **Série DIO Azure Databricks:** [1 · custos](https://github.com/gorc-supply/dio-azure-databricks-01-adf-custos) · [2 · redundância](https://github.com/gorc-supply/dio-azure-databricks-02-adf-redundancia) · **3 · notebooks e DevOps** (este) · [4 · ADF no Azure DevOps](https://github.com/gorc-supply/dio-azure-databricks-04-adf-devops)

> **English summary.** Third project of my DIO Azure Databricks series. The synthetic ERP extract from challenge 2 (inventory movements, purchase orders, materials and suppliers) is loaded into a Unity Catalog volume and processed by versioned Databricks notebooks (bronze → silver → gold) that answer real stockroom questions: daily consumption, reorder-point coverage, supplier lead-time drift, late purchase-order lines and ABC reclassification. I built part of it with the Databricks Assistant (Genie Code) and documented what it got right and what it caught in my own code. The notebooks live in Azure Repos through a Databricks Git folder. A YAML pipeline on a self-hosted agent lints, tests and validates every PR, then deploys a Declarative Automation Bundle whose job runs on a Single Node job cluster as a service principal. No personal access token was used anywhere. Total cluster time: 46 minutes; estimated cost: about R$ 3.

## O desafio e a série

Este é o terceiro desafio da formação de Azure Databricks da DIO: *"Criando e versionando notebooks com IA no Azure Databricks"*. Eu segui o mesmo fio dos anteriores, que é o almoxarifado e o MRP onde trabalhei por anos.

- [Desafio 1](https://github.com/gorc-supply/dio-azure-databricks-01-adf-custos): Azure Data Factory e controle de custos.
- [Desafio 2](https://github.com/gorc-supply/dio-azure-databricks-02-adf-redundancia): ingestão com redundância e o gerador do "ERP fictício" (mesma semente que uso aqui).
- **Desafio 3 (este):** os arquivos do Desafio 2 entram no Databricks e viram análise, com notebooks versionados, IA no desenvolvimento e CI/CD.

## Arquitetura

```mermaid
flowchart LR
    subgraph PC["Meu PC"]
        GEN["data/generate.py<br/>4 arquivos .txt"] -->|"databricks fs cp (CLI)<br/>+ upload pela interface"| VOL
        AG["agente self-hosted<br/>agente-pc-dio"]
    end
    subgraph ADO["Azure DevOps · gorc-supply/dio-databricks"]
        REPO["Azure Repos<br/>main protegida por policy"]
        PIPE["pipeline YAML<br/>CI: ruff · pytest · notebooks · bundle validate<br/>CD: bundle deploy · job manual"]
        VG["variable group<br/>OAuth M2M do SP"]
        REPO --> PIPE
        VG --> PIPE
        PIPE --> AG
    end
    subgraph DBX["Azure Databricks Premium · Brazil South"]
        GF["Git folder<br/>(token Entra, sem PAT)"]
        ASSIST["Genie Code<br/>(Assistant)"]
        CL["cluster Single Node<br/>D4ds_v4 · 18 LTS"]
        JOB["job do bundle<br/>job cluster Single Node<br/>run as sp-dio-dbx-cicd-003"]
        subgraph UC["Unity Catalog · schema almoxarifado"]
            VOL["volume arquivos/bronze"] --> B["bronze_*"] --> S["silver_* + quarentena"] --> G["gold_*"]
        end
        GF --> CL
        ASSIST -.-> GF
        CL --> UC
        JOB --> UC
    end
    GF <-->|"branch, commit, push"| REPO
    AG -->|"bundle deploy / run"| JOB
    REPO -->|"cópia sem e-mail pessoal"| GH["GitHub (público)"]
```

## Passo a passo

**1. Infraestrutura.** O workspace foi criado por Bicep ([infra/bicep/main.bicep](infra/bicep/main.bicep)), com `validate` e `what-if` antes, tags `desafio = 03` e `expira-em`, e orçamento de R$ 30 com alertas em 50/80/100%. A avaliação gratuita recusou o tier Trial. Fui para o Premium, que de qualquer forma é o que tem Unity Catalog e Assistant. A rede ficou sem secure cluster connectivity, para não nascer um NAT gateway cobrando por hora ([ADR-001](docs/decisions/ADR-001-regiao-tier-vm-rede.md)). O primeiro acesso exigiu concluir o cadastro da conta Databricks no navegador; até isso acontecer, a API respondia "workspace not found" ([ADR-002](docs/decisions/ADR-002-tecnicas-databricks.md)).

![Workspace com os notebooks implantados pelo bundle](images/01-workspace.png)

**2. Cluster.** Single Node, `Standard_D4ds_v4` (4 vCPU, 16 GB, 0,75 DBU/h), runtime 18 LTS, modo dedicado, sem Photon, auto-terminação em 10 minutos. Criado pela CLI ([scripts/04_databricks.sh](scripts/04_databricks.sh)) e desligado por ela no fim do bloco.

![Configuração do cluster](images/02-cluster-config.png)

**3. Arquivos no volume.** O schema `almoxarifado` e o volume `arquivos` foram criados pela CLI. Três arquivos entraram com `databricks fs cp` ([evidencias/04-importacao-cli.txt](evidencias/04-importacao-cli.txt)) e o maior, `movimentos_estoque.txt` (8.000 linhas), entrou pela interface, para mostrar os dois caminhos.

![Upload pela interface do Catalog Explorer](images/03-volume-importacao.png)

**4. Camadas.** O `99_orquestracao` roda 02 → 03 → 04 com `dbutils.notebook.run`. Saíram 15 tabelas Delta: 4 bronze, 5 silver (com a quarentena) e 6 gold. As 11.385 linhas da bronze chegaram íntegras à silver (0 duplicatas, 0 em quarentena), conferidas contra a contagem de linhas dos arquivos.

![Tabelas no Unity Catalog](images/04-catalog-tabelas.png)

**5. Análises.** O `04_analises_gold` tem widgets de período, classe ABC e fornecedor (hoje num painel lateral) e responde cinco perguntas de almoxarifado.

![Filtros](images/05-notebook-filtros.png)
![Lead time confirmado × cadastrado por fornecedor](images/06-notebook-sumarizacao.png)
![Curva de Pareto do consumo real](images/07-notebook-visualizacao.png)

**6. Git folder → PR → main.** No Databricks, criei a branch `feature/analises-gold`, fiz commit e push das células escritas com o Assistant e abri o PR no Azure DevOps. O CI reprovou o primeiro commit (veja abaixo), passou depois do ajuste, e o merge foi feito.

![Git folder: branch, diff e commit](images/11-git-folder.png)
![Azure Repos](images/12-azure-repos.png)
![Pull request com a validação do pipeline](images/13-pull-request.png)

**7. Pipeline e job.** O merge na `main` dispara o deploy do bundle. Rodei o job uma vez pelo pipeline: 10 min 40 s, como o service principal, mesmos números da execução interativa.

![Pipeline](images/14-pipeline-ci-cd.png)
![Execução do job](images/15-job-run.png)

## Organização, exportação e reúso dos notebooks

```
notebooks/   00_config · 01_utils · 02_ingestao_bronze · 03_silver · 04_analises_gold · 05_com_assistente_ia · 99_orquestracao
src/almox_utils/   colunas.py · qualidade.py · metricas.py   (testado com pytest no CI, sem cluster)
exports/     html/ e ipynb/ (os notebooks com saídas) · execucao-job/ (as execuções do job, com saídas)
```

- **Formato fonte (`.py`) no Git.** O diff fica legível no PR, o ruff roda em cima e não há saída de célula misturada com código. As saídas ficam em `exports/`.
- **`%run` × `dbutils.notebook.run`.** `00_config` e `01_utils` são incluídos com `%run`, porque precisam compartilhar variáveis. As etapas rodam com `dbutils.notebook.run`, isoladas, com parâmetros e retorno em JSON. A tabela comparando os dois está no próprio `99_orquestracao`.
- **Lógica fora do notebook.** Cobertura, ABC, regras de qualidade e normalização de colunas estão em `src/almox_utils`. O notebook importa, e o CI testa sem ligar cluster (31 testes).
- **Exportação.** Pela interface (File → Export: Source, HTML, IPython, DBC) ou pela CLI (`databricks workspace export --format HTML|JUPYTER`). Os HTML do Databricks embutem o notebook em base64; o [tools/sanitizar_exports.py](tools/sanitizar_exports.py) decodifica, troca IDs e o ID do workspace por zeros e confere antes do commit.

![Exportação](images/16-exportacao.png)

## IA no desenvolvimento (Databricks Assistant / Genie Code)

Fiz quatro interações no workspace: gerar o cálculo de cobertura, gerar o gráfico mensal por classe ABC, explicar a célula mais densa do `03_silver` e corrigir um erro proposital com **Diagnose error**. O registro completo, com prompts, respostas e prints, está em [docs/assistente-ia.md](docs/assistente-ia.md).

O que tirei: ele acerta nomes de coluna porque consulta o esquema antes de escrever, e agora é um agente que edita o notebook. Por isso eu digo *onde* quero o código. Na geração ele ignorou o widget de data de referência que o projeto já tinha; revisar continua sendo trabalho meu. A contribuição mais valiosa foi na explicação: ele achou **duas falhas reais na minha quarentena** (o valor original some depois do `try_cast` e linhas com chave nula colapsam na deduplicação sem chegar à quarentena). Nestes dados não há efeito, mas ficou registrado como pendência.

![Geração de código](images/08-assistente-geracao.png)
![Explicação, com os dois problemas encontrados](images/09-assistente-explicacao.png)
![Diagnose error](images/10-assistente-correcao.png)

## CI/CD

O detalhe está no [ADR-003](docs/decisions/ADR-003-azure-devops.md). Em resumo:

- **CI** em todo push e em todo PR (via policy de branch, porque o Azure Repos ignora o bloco `pr:`): ruff, pytest, checagem dos notebooks e `bundle validate`.
- **CD** só na `main`: `bundle deploy -t dev`. O job roda só quando o parâmetro `runJob` é marcado, para não ligar cluster a cada push.
- **Agente self-hosted** no meu PC, porque organização nova não tem paralelismo hospedado gratuito sem pedido.
- **Nenhum PAT.** A organização foi ligada ao mesmo diretório do Azure, e push, REST, registro do agente e Git folder usam token Entra de curta duração. O único segredo é o OAuth do service principal, com 2 dias de vida, numa variável secreta.

O CI se pagou no segundo PR. O Databricks grava o `.py` do notebook sem quebra de linha no fim, o ruff reprovou (`W292`), e eu liberei a regra só para `notebooks/*.py`.

Também apareceu um problema que eu não tinha previsto: os merges do Azure DevOps e os commits do Git folder levam o e-mail da conta Microsoft. O GitHub público recebe uma cópia com esse e-mail trocado pelo noreply ([scripts/publicar-github.sh](scripts/publicar-github.sh)).

## Custos

<!-- ATUALIZAR: valor real da Análise de Custo (dia seguinte), filtrado pela tag desafio = 03 e pelos dois grupos de recursos -->

Cluster ligado por **46,3 minutos** no total: 35,7 do interativo e 10,7 do job cluster, de um teto de 120 ([evidencias/cluster-uptime.md](evidencias/cluster-uptime.md)). Pela tabela de preços em BRL, a **estimativa é de cerca de R$ 3,25**, tudo dentro do crédito da avaliação. Conta detalhada e pendência do valor real em [docs/custos.md](docs/custos.md).

Uma observação prática: a mesma hora de processamento sai quase pela metade no job cluster (DBU de Jobs a R$ 1,61 contra R$ 2,96 da All-purpose).

## O que os dados mostram

Os números são **sintéticos** (gerador com semente fixa do Desafio 2). Eles mostram o método, não a realidade de nenhuma empresa. Mesmo assim, as perguntas são as que eu fazia no almoxarifado:

- **Cobertura do ponto de pedido:** 30 dos 400 materiais têm ponto de pedido que não cobre o próprio lead time no consumo real dos últimos 90 dias. É o MRP disparando a compra tarde demais.
- **Lead time:** o fornecedor que mais atrasa confirma, em média, 6,7 dias acima do lead time cadastrado. Como o MRP planeja com o cadastro, o pedido já nasce atrasado.
- **Pedidos:** 1.157 dos 1.490 itens de pedido do período têm entrega confirmada além do lead time do cadastro.
- **ABC:** reclassificando pelo valor de consumo real, 84 materiais mudam de classe. Classe errada significa política de estoque e frequência de contagem erradas.

## Possibilidades

- **Lakeflow Declarative Pipelines (antigo DLT):** a silver com expectativas declarativas no lugar das minhas regras em Python. Fiquei fora por custo.
- **Linhagem no Unity Catalog:** do arquivo no volume até a gold, para auditoria.
- **Power BI** em cima da gold, com o comprador filtrando por fornecedor.
- **Previsão de consumo** por material para recalcular o ponto de pedido, em vez de só medir se ele está certo.
- **Corrigir as duas falhas da quarentena** que o Assistant encontrou.

## Microsoft Learn

Os módulos que mais ajudaram estão em [docs/referencias.md](docs/referencias.md), junto com a documentação que consultei para cada decisão: *Explore Azure Databricks*, *Use Apache Spark in Azure Databricks*, *Manage data with Delta Lake*, *Implement CI/CD workflows in Azure Databricks* e *Automate workloads with Azure Databricks Jobs*.

## Reproduzir e limpar

```bash
# 1. infraestrutura (cria o .env a partir do .env.example antes)
bash scripts/02_infra.sh all
# 2. abrir o workspace no navegador e concluir o cadastro da conta Databricks (sem isso a API não responde)
# 3. Unity Catalog, arquivos e cluster
python data/generate.py
bash scripts/04_databricks.sh uc
for f in materiais fornecedores pedidos_compra movimentos_estoque; do bash scripts/04_databricks.sh upload $f.txt; done
bash scripts/04_databricks.sh cluster      # ... rodar os notebooks pelo Git folder ...
bash scripts/04_databricks.sh parar
# 4. Azure DevOps (organização ligada ao diretório do Azure)
python tools/azdo.py vg && python tools/azdo.py pipeline && python tools/azdo.py policy
powershell -File scripts/agente/instalar-agente.ps1 -OrgUrl https://dev.azure.com/<org>
```

Limpeza: `python tools/azdo.py desligar`, `instalar-agente.ps1 -Remover` e `az group delete -n rg-dio-dbx-dev-brs-003`. O grupo gerenciado do Databricks vai junto. Os detalhes e o estado atual estão em [PENDENCIAS.md](PENDENCIAS.md).

![Limpeza](images/17-limpeza.png)
