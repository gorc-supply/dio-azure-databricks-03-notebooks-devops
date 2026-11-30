# ADR-003 — Azure DevOps: organização, autenticação sem PAT, agente e pipeline

- **Data:** 30/11/2026
- **Status:** aceito

## 1. Organização e projeto

- Organização **`gorc-supply`**, criada na conta Microsoft pessoal. O cadastro não perguntou região.
- Projeto **`dio-databricks`**, **privado**, Git, processo Basic. Projetos públicos foram descontinuados no Azure DevOps ([Learn](https://learn.microsoft.com/azure/devops/organizations/projects/public-projects-retirement?view=azure-devops)), então o código público fica no GitHub e o Azure Repos é o "repositório da empresa".

## 2. Organização ligada ao diretório do Azure: nada de PAT

A organização nasceu ligada só à conta Microsoft (MSA). Com isso, o token Entra do `az login` era recusado (HTTP 401) e eu teria três PATs para gerir: um para o push, um para registrar o agente e outro para o Git folder do Databricks.

Liguei a organização ao **Diretório Padrão**, o mesmo tenant da assinatura e do Databricks (Organization settings → Microsoft Entra → Connect directory). Quem fez a conexão foi o próprio dono da conta, na janela do navegador, porque ela troca a forma de login. Depois disso:

| Uso | Como autentica | Segredo guardado |
|---|---|---|
| `git push/fetch` no Azure Repos | token Entra de curta duração passado por `GIT_CONFIG_*` ([scripts/git-azure.sh](../../scripts/git-azure.sh)) | nenhum |
| REST do Azure DevOps (variable group, pipeline, policy, PR) | mesmo token, em [tools/azdo.py](../../tools/azdo.py) | nenhum |
| registro do agente self-hosted | token Entra em `VSTS_AGENT_INPUT_TOKEN`, apagado em seguida ([scripts/agente/instalar-agente.ps1](../../scripts/agente/instalar-agente.ps1)) | o agente guarda a própria credencial, gerada no registro |
| Git folder do Databricks | token Entra do usuário, automático no mesmo tenant | nenhum ("Linked accounts" vazio) |
| pipeline → Databricks | OAuth M2M do service principal `sp-dio-dbx-cicd-003` | **um** segredo, com vida de 2 dias, como variável secreta no variable group `vg-databricks-dev` |

**Por que REST e não `az devops`:** depois da conexão, a extensão `azure-devops` seguiu recebendo `TF400813` (usuário não autorizado), enquanto a REST aceitava o mesmo usuário com o token do `az account get-access-token`. Em vez de brigar com o cache da extensão, escrevi o `tools/azdo.py`, com umas 200 linhas de `urllib`.

**Efeito colateral:** a sessão antiga do navegador (MSA) passou a ver "401 – you do not have access". É preciso sair e entrar de novo com a identidade do diretório. O Learn avisa isso no passo "Sign out" da conexão.

## 3. Agente self-hosted no PC

Organização nova não recebe paralelismo hospedado gratuito sem pedido de liberação ([Learn](https://learn.microsoft.com/azure/devops/pipelines/licensing/concurrent-jobs?view=azure-devops)). O self-hosted gratuito (1 job) é automático. O agente `agente-pc-dio` roda no meu PC, no pool `Default`, em modo **interativo** (`run.cmd`), só enquanto a sessão dura. Não é serviço do Windows.

- Python 3.12 foi copiado para o cache de ferramentas do agente (`_work/_tool/Python/3.12.x/x64` + `x64.complete`), e o `UsePythonVersion@0` do YAML funciona igual ao do agente hospedado.
- A CLI do Databricks é instalada pelo template [tools/ci/install-databricks-cli.yml](../../tools/ci/install-databricks-cli.yml), com versão fixa (1.28.0), no Windows e no Linux. Trocar o pool por `vmImage: ubuntu-latest` funciona sem mexer em mais nada.

## 4. Pipeline `dio-databricks-ci-cd`

- **CI** em todo push para `main` e `feature/*`: Python 3.12, `ruff`, `pytest` (com resultado publicado), checagem dos notebooks em formato fonte e `databricks bundle validate` autenticado como o service principal.
- **Validação de PR:** no Azure Repos, o bloco `pr:` do YAML é ignorado. A validação vem da **policy de branch** "Build validation" na `main`, bloqueante, que aponta para o mesmo pipeline. A `main` só recebe mudança por PR: até o meu push direto foi recusado, como deveria.
- **CD**, só na `main` depois do CI: `databricks bundle deploy -t dev` em `/Workspace/Shared/dio-desafio-03`.
- **Job**, manual: o parâmetro `runJob` (padrão `false`) roda `bundle run almox_orquestracao`. O padrão desligado evita ligar cluster a cada push. Rodei uma vez com `runJob=true` (run 9) e o job terminou com SUCCESS em 10 min 40 s, rodando como o service principal.

## 5. O que o CI pegou

O primeiro commit feito **pelo Git folder do Databricks** (PR 2) reprovou no `ruff`: `W292 No newline at end of file` no `notebooks/05_com_assistente_ia.py`. O Databricks grava o `.py` do notebook sem quebra de linha no fim. Como isso vai se repetir em todo commit feito pela interface, liberei o `W292` só para `notebooks/*.py` no `pyproject.toml`, e o PR passou. É exatamente para isso que a validação de PR existe.

## 6. E-mail pessoal nos commits

Os merges de PR feitos pelo Azure DevOps e os commits do Git folder saem com o **e-mail da conta Microsoft** como autor. No Azure Repos (privado) isso é normal. No GitHub (público), não.

O GitHub passa a receber uma cópia da `main` do Azure Repos com esses e-mails trocados pelo noreply do GitHub ([scripts/publicar-github.sh](../../scripts/publicar-github.sh)). O e-mail é lido do `az` em tempo de execução e o script confere que não sobrou nenhum antes de publicar. A reescrita é determinística, então as publicações seguintes são fast-forward.

A primeira publicação precisou reescrever commits já públicos. Esse force push ficou para o dono do repositório autorizar ([PENDENCIAS.md](../../PENDENCIAS.md)).

## 7. Limpeza

No fim do dia: pipeline desabilitado (`python tools/azdo.py desligar`, `queueStatus = disabled`), agente removido do pool e a pasta dele apagada (`instalar-agente.ps1 -Remover`), segredo OAuth do service principal morrendo com o workspace. A organização e o projeto ficam, com o histórico de PRs e de execuções.
