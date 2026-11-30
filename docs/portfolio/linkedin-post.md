# Rascunho: post no LinkedIn

> Publicar depois de conferir o README no GitHub. Trocar `[VALOR REAL]` pelo custo da Análise de Custo do dia seguinte, ou manter "cerca de R$ 3 de crédito", que é a estimativa. Imagem sugerida: `images/09-assistente-explicacao.png` ou `images/13-pull-request.png`.

---

Terceiro desafio da série de Azure Databricks da DIO: notebooks versionados, IA no desenvolvimento e CI/CD.

O "ERP" de almoxarifado do desafio anterior virou análise no Databricks: consumo real, cobertura do ponto de pedido, lead time confirmado × cadastrado e reclassificação ABC. Os notebooks ficam no Azure Repos. Todo PR passa por lint, testes e validação do bundle, e o merge na main faz o deploy de um job que roda como service principal.

Duas coisas me surpreenderam:

O Databricks Assistant foi mais útil revisando do que gerando. Pedi que explicasse a célula de quarentena para alguém de almoxarifado, e ele achou duas falhas reais no meu código, que eu não tinha visto.

O CI se pagou no segundo PR. O primeiro commit feito pela interface do Databricks reprovou no lint, por um detalhe de como o arquivo é salvo.

Sem nenhum token pessoal: tudo com Microsoft Entra. Cluster ligado por 46 minutos, custo de [VALOR REAL], tudo apagado no mesmo dia.

https://github.com/gorc-supply/dio-azure-databricks-03-notebooks-devops

#Azure #Databricks #AzureDevOps #EngenhariaDeDados #SupplyChain #DIO
