# Pendências e estado final (30/11/2026)

## Status por fase

| Fase | Status | Observação |
|---|---|---|
| 0 · Diagnóstico e plano | ✅ | [ADR-000](docs/decisions/ADR-000-plano.md) |
| 1 · Fundação do repositório | ✅ | `.gitignore`, `.env.example`, `check-secrets`, remote `origin` |
| 2 · Azure DevOps | ✅ | org `gorc-supply`, projeto privado `dio-databricks`, ligado ao diretório do Azure, remote `azure` |
| 3 · Workspace (Bicep) | ✅ | Premium (Trial recusado), sem NAT, orçamento R$ 30 com alertas, tags |
| 4 · CLI, cluster, UC, importação | ✅ | schema, volume, 3 arquivos pela CLI + 1 pela interface |
| 5 · Notebooks e testes | ✅ | 00–05 e 99 executados; 31 testes pytest |
| 6 · Databricks Assistant | ✅ | 4 interações reais, [docs/assistente-ia.md](docs/assistente-ia.md) |
| 7 · Git folder → PR → merge | ✅ | branch criada no Databricks, PR 2 (CI reprovou e depois passou), merge |
| 8 · Bundle + pipeline | ✅ | CI/CD verdes, job executado uma vez (SUCCESS, rodando como SP) |
| 9 · Exportações e docs | ✅ | `exports/` sanitizado, README, ADRs 000–003, custos |
| 10 · Prints | ⚠️ | 16 prints verificados; **12, 13 e 14 (telas do Azure DevOps) pendentes** |
| 11 · Limpeza e portfólio | ⚠️ | Azure, pipeline e agente limpos; **GitHub sem a última publicação** |
| 12 · Este relatório | ✅ | |

## Prints

| # | Print | Verificação |
|---|---|---|
| 01 | [workspace](images/01-workspace.png) | OK |
| 02 | [cluster-config](images/02-cluster-config.png) | OK |
| 03 | [volume-importacao](images/03-volume-importacao.png) | OK |
| 04 | [catalog-tabelas](images/04-catalog-tabelas.png) | OK |
| 05 | [notebook-filtros](images/05-notebook-filtros.png) | OK |
| 06 | [notebook-sumarizacao](images/06-notebook-sumarizacao.png) | OK |
| 07 | [notebook-visualizacao](images/07-notebook-visualizacao.png) | OK |
| 08 | [assistente-geracao](images/08-assistente-geracao.png) (+ [08b gráfico](images/08b-assistente-grafico.png)) | OK |
| 09 | [assistente-explicacao](images/09-assistente-explicacao.png) | OK |
| 10 | [assistente-correcao](images/10-assistente-correcao.png) | OK |
| 11 | [git-folder](images/11-git-folder.png) | OK |
| 12 | azure-repos | **pendente** (login no Azure DevOps) |
| 13 | pull-request | **pendente** (login no Azure DevOps) |
| 14 | pipeline-ci-cd | **pendente** (login no Azure DevOps) |
| 15 | [job-run](images/15-job-run.png) | OK |
| 16 | [exportacao](images/16-exportacao.png) | OK |
| 17 | [limpeza](images/17-limpeza.png) | OK |

Dados sensíveis: máscara no DOM antes de cada print, depois OCR com Tesseract ([images/VERIFICACAO.md](images/VERIFICACAO.md)) e conferência a olho. Nenhum GUID, e-mail, tenant ou URL/ID de workspace nos 16 prints. O `check-secrets` passou antes de cada push.

## Cluster e crédito

**46,3 de 120 minutos** (39%): interativo 35,7 min, job cluster 10,7 min ([evidencias/cluster-uptime.md](evidencias/cluster-uptime.md)). **Estimativa ≈ R$ 3,25** de crédito ([docs/custos.md](docs/custos.md)).

## Limpeza

| Onde | Estado |
|---|---|
| Azure | `rg-dio-dbx-dev-brs-003` e o grupo gerenciado apagados; orçamentos órfãos 001, 002 e 003 apagados; `budget-dio-dbx-sub-glb-000` mantido |
| Azure DevOps | pipeline desabilitado, policy da `main` desligada, agente removido do pool; organização e projeto mantidos |
| PC | pasta do agente apagada; perfil `dio03` removido do `~/.databrickscfg`; perfil do Chromium (`%LOCALAPPDATA%\dio-azure-playwright`) mantido para as pendências |
| Segredos | nenhum PAT criado; o segredo OAuth do service principal morreu com o workspace (e expiraria em 2 dias de qualquer forma) |

## Pendências (para você)

1. **Publicar no GitHub sem o e-mail pessoal** (URGENTE, mas sem custo por hora: o Azure já foi apagado). Os merges do Azure DevOps e o commit do Git folder levam o e-mail da conta Microsoft. O GitHub público já tem um deles (merge do PR 1). Para reescrever a cópia do GitHub com o noreply, é preciso forçar o push uma vez (≈ 1 min):
   ```bash
   bash scripts/publicar-github.sh --forcar
   ```
   Depois, o GitHub pode continuar mostrando o commit antigo por SHA (cache). Para apagar de vez, peça a remoção pelo [suporte do GitHub](https://support.github.com/request) citando o repositório (≈ 5 min).
2. **Prints 12, 13 e 14** (≈ 10 min). No Chromium do Playwright (`tools/screenshots/navegador_cdp.py`), abra `https://dev.azure.com/gorc-supply`, clique em *Sign out and login with different account* e entre com a conta do Outlook pelo **Diretório Padrão**. Depois peça para eu capturar: Repos (12), PR 2 com a validação (13) e a execução 9 do pipeline (14). Os prints passam pelo `verify.py` como os outros.
3. **Custo real** (amanhã, 01/12, ≈ 5 min). No portal: Gerenciamento de Custos → Análise de custo, escopo da assinatura, filtro pela tag `desafio = 03` **e** pelos grupos `rg-dio-dbx-dev-brs-003` e `rg-dio-dbx-dev-brs-003-dbw-managed` (as tags do cluster chegam à VM como `x_desafio`). Troque a estimativa em [docs/custos.md](docs/custos.md) e no README (marcadores `<!-- ATUALIZAR -->`) e adicione o print.
4. **Grupo `VisualStudioOnline-…`** (opcional, ≈ 1 min). O Azure DevOps criou um grupo de recursos vazio, sem tags e sem custo, em Brazil South. Pode ficar; se quiser apagar: `az group delete -n <nome> --yes`.
5. **Duas falhas da quarentena** que o Assistant achou (backlog, sem prazo): guardar a linha bruta antes do `try_cast` e mandar chave nula para a quarentena antes do `row_number` no `03_silver`.
6. **Portfólio**: [post do LinkedIn](docs/portfolio/linkedin-post.md) e [texto do card](docs/portfolio/card-site.md), para publicar depois do item 1.

## Decisões

- [ADR-000 · Plano](docs/decisions/ADR-000-plano.md)
- [ADR-001 · Região, tier, VM e rede](docs/decisions/ADR-001-regiao-tier-vm-rede.md)
- [ADR-002 · Decisões técnicas no Databricks](docs/decisions/ADR-002-tecnicas-databricks.md)
- [ADR-003 · Azure DevOps, autenticação sem PAT, agente e pipeline](docs/decisions/ADR-003-azure-devops.md)

## Links

- GitHub: https://github.com/gorc-supply/dio-azure-databricks-03-notebooks-devops
- Azure DevOps: https://dev.azure.com/gorc-supply/dio-databricks (privado)
