# ADR-002 — Decisões técnicas no Databricks

- **Data:** 30/11/2026
- **Status:** aceito

## 1. Primeiro acesso: o cadastro da conta Databricks travava a API

O ARM marcou o workspace como `Succeeded`, mas por horas a API respondia `Did not find workspace with specified org ID`, tanto pela CLI quanto por chamada direta com token Entra. A raiz do workspace devolvia:

```
{"error":"azure_pending_signup_redirect_required","redirect_url":"https://login.azuredatabricks.net/signup?..."}
```

Era o primeiro workspace do tenant, então a **conta** Databricks (o nível acima dos workspaces, onde mora o metastore do Unity Catalog) ainda não existia. Ela só nasce quando alguém passa pela tela de cadastro e aceita os termos da Databricks. Depois disso:

- a API passou a reconhecer meu usuário, já no grupo `admins`;
- o Unity Catalog foi habilitado sozinho: metastore regional e catálogo do workspace `dbw_dio_dbx_dev_brs_003`, que virou o catálogo padrão.

Lição para o roteiro de reprodução: abrir o workspace no navegador e concluir o cadastro **antes** de qualquer comando da CLI.

## 2. Runtime: 18 LTS (Scala 2.13, Spark 4.1)

`databricks clusters spark-versions` lista quatro LTS: 18 (x86 e aarch64), 17.3 e 16.4. Fiquei com `18.x-scala2.13`, a LTS mais nova, igual no cluster interativo e no job do bundle.

A detecção automática do script pegava `18.x-aarch64-scala2.13` primeiro, porque as duas têm o mesmo número. Essa é a variante ARM, que não roda no `Standard_D4ds_v4` (x86). Ela agora é filtrada.

## 3. Tipo de nó conferido no workspace

`databricks clusters list-node-types` confirma o que o ADR-001 tinha visto pelo `az vm list-skus`:

- `Standard_D4ds_v4` e `Standard_E4ds_v4` liberados;
- `DS3_v2`, `D4s_v3`, `D4ds_v5` e `F4s_v2` aparecem como `NotEnabledOnSubscription`.

O D4ds_v4 tem 4 vCPU e 16 GiB, metade da memória do E4ds_v4, e é mais barato.

## 4. Modo de acesso: dedicado (SINGLE_USER), sem Photon

- **Dedicado** (`data_security_mode = SINGLE_USER`) é o modo que roda Python, UDF e `dbutils.notebook.run` sem as restrições do modo padrão compartilhado e continua governado pelo Unity Catalog.
- **Photon** fica desligado (`runtime_engine = STANDARD`). Ele dobra a taxa de DBU e não faz diferença com 11 mil linhas.

## 5. Onde os arquivos entram: volume do Unity Catalog, não DBFS

`/Volumes/<catálogo>/almoxarifado/arquivos/bronze/`. Volumes são o caminho recomendado pelo Learn para arquivos não tabulares com governança do UC. A raiz do DBFS e os mounts estão em desuso.

Três arquivos entraram pela CLI (`databricks fs cp`, registrado em `evidencias/04-importacao-cli.txt`) e um pela interface: "Upload to this volume" no Catalog Explorer, print 03. Os dois caminhos chegam no mesmo lugar.

## 6. Organização dos notebooks

- `00_config` e `01_utils` são incluídos com `%run`: compartilham variáveis e funções no mesmo contexto.
- `99_orquestracao` chama 02, 03 e 04 com `dbutils.notebook.run`: cada etapa roda isolada, recebe parâmetros e devolve um JSON pelo `dbutils.notebook.exit`, que o orquestrador junta num resumo.
- A lógica testável (normalização de colunas, regras de qualidade, cobertura, ABC) fica em `src/almox_utils`, coberta por pytest no CI. Os notebooks só importam.

## 7. SQL warehouse que veio de brinde

O workspace já nasce com um "Serverless Starter Warehouse". Ele está parado (`STOPPED`, auto-stop em 10 min) e não é usado. As regras de custo proíbem SQL warehouse, e nenhum notebook aqui depende dele.

O cuidado é não abrir pré-visualização de tabela no Catalog Explorer, porque ela pode ligá-lo. O estado dele é conferido junto com o do cluster no fim de cada bloco. Ele é apagado junto com o resource group na limpeza.

## 8. Quem grava as tabelas: eu no notebook, o service principal no job

O job do bundle roda como o service principal `sp-dio-dbx-cicd-003`. As mesmas tabelas são gravadas por mim nos notebooks interativos. No Unity Catalog, `saveAsTable` em modo `overwrite` vira `CREATE OR REPLACE`, e isso exige ser **dono** da tabela.

Tentei primeiro um grupo dono com os dois como membros. Grupo criado pela API do workspace é local, e o Unity Catalog só aceita grupos de **conta** (`Could not find principal`). Criar grupo de conta pediria virar account admin no console de conta só para isso. Apaguei o grupo local.

Fiquei com uma solução de menos privilégio:

- `gravar_delta` cria a tabela na primeira vez (`saveAsTable`). Nas seguintes troca só os dados com `writeTo(t).overwrite(lit(True))`, um `INSERT OVERWRITE` que pede apenas `MODIFY`.
- O service principal recebeu só `USE CATALOG` no catálogo, `USE SCHEMA`, `SELECT`, `MODIFY` e `CREATE TABLE` no schema, e `READ VOLUME` no volume ([evidencias/04-grants-sp.txt](../../evidencias/04-grants-sp.txt)).
- Ele tem as permissões de workspace `workspace-access` e `allow-cluster-create`, essa última para subir o job cluster. Não é admin do workspace.

Custo da escolha: se o esquema de uma tabela mudar, a regravação falha em vez de trocar o esquema em silêncio. Para dado de ERP isso é até desejável.

## 9. Git folder autenticado pelo Entra

Com a organização do Azure DevOps ligada ao mesmo diretório do Databricks (ADR-003), o Git folder clona e faz push com o token Entra do próprio usuário. Não há PAT guardado no Databricks ("Linked accounts" ficou vazio), conforme o Learn: *"By default, Git integration uses your Microsoft Entra ID token if you don't enter a token"*.
