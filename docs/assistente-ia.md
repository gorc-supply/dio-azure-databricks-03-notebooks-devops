# Databricks Assistant (Genie Code): o que pedi, o que veio e o que corrigi

Usei o Assistant dentro do workspace, no notebook [`05_com_assistente_ia`](../notebooks/05_com_assistente_ia.py), em 30/11/2026. Na interface ele já se chama **Genie Code** e funciona como agente: lê o notebook, consulta o esquema das tabelas, edita células e mostra um diff que eu aceito ou rejeito. Ele vem habilitado por padrão no Premium ([DatabricksIQ](https://learn.microsoft.com/azure/databricks/databricksiq/)). Não liguei nada.

Foram quatro interações, todas em português, menos a 4, que é um botão. O código gerado entrou no repositório por um commit feito pelo próprio Git folder do Databricks, no PR 2 do Azure DevOps.

| # | Pedido | Tipo | Resultado | Correção minha |
|---|---|---|---|---|
| 1 | Cobertura de estoque por material em PySpark | geração de código | código correto, com comentários; ele conferiu o resultado com uma consulta à parte | nenhuma no cálculo; ver ressalva |
| 2 | Gráfico de barras empilhadas do consumo mensal por classe ABC | geração + visualização | gráfico e tabela corretos, totais conferidos | nenhuma |
| 3 | Explicar a célula de tipagem, deduplicação e quarentena do `03_silver` | explicação | explicação clara, e ele achou **dois problemas reais** no meu código | registrei como pendência (abaixo) |
| 4 | **Diagnose error** num erro proposital | diagnóstico e correção | achou os dois erros, inclusive o que ainda não tinha aparecido | nenhuma |

---

## 1 · Cobertura de estoque por material (geração de código)

**Prompt** (no painel do Genie Code):

> Usando as tabelas silver_materiais e silver_movimentos do schema almoxarifado, gere código PySpark que calcule, por material, o consumo médio diário das SAIDAS nos últimos 90 dias e a cobertura do ponto de pedido em dias (ponto_pedido dividido pelo consumo médio diário). Ordene pelos materiais com menor cobertura. Coloque o código na célula 4, abaixo do título '1 · Cobertura de estoque por material', no lugar do comentário.

A última frase eu acrescentei. Sem ela, um agente que edita o notebook escolhe sozinho onde pôr o código.

**O que ele fez:** inspecionou o esquema das duas tabelas silver, escreveu 38 linhas de PySpark na célula 4 e mostrou o diff para eu aceitar. Na resposta ele explicou as escolhas:

- a janela de 90 dias conta a partir do último dia com movimento (29/11/2026), não de hoje, "porque os dados são sintéticos", e deixou um comentário indicando onde trocar por `F.current_date()`;
- dias sem saída contam como zero no consumo médio;
- material sem saída fica com cobertura nula e vai para o fim da lista;
- os três primeiros são MAT-000037 (10,3 dias), MAT-000027 (11,4) e MAT-000301 (12,0).

Ele disse que não executou a célula, mas rodou a mesma lógica à parte e conferiu os cinco primeiros com uma consulta SQL independente.

**Ressalva minha:** o projeto já tem a data de referência como widget (`DATA_REFERENCIA`, no `00_config`), e o Assistant calculou a dele com `max(data)`. Com estes dados dá no mesmo (29/11/2026), mas num ERP real eu trocaria pelo widget, para o notebook responder "como estava no dia X". A definição de cobertura é a mesma do `04_analises_gold`.

![Geração de código](../images/08-assistente-geracao.png)

## 2 · Consumo mensal por classe ABC (geração + visualização)

**Prompt:**

> Crie um gráfico de barras empilhadas do consumo mensal (quantidade das SAIDAS) por classe_abc a partir de silver_movimentos, com matplotlib, mês no eixo X. Coloque o código na célula 6, abaixo do título '2 · Consumo mensal por classe ABC', no lugar do comentário, e execute a célula.

**O que ele fez:** escreveu o código (agregação por `yyyy-MM` e classe, pivot em pandas, barras empilhadas na ordem A, B, C), executou e mostrou a tabela usada no gráfico. Por conta própria, fez duas observações que eu também faria:

- **Conferência:** a soma dos meses de cada classe bate com os totais da célula 9 (A 193.465; B 233.206; C 262.723).
- **Meses incompletos:** os movimentos vão de 30/08 a 29/11/2026. Agosto tem só dois dias e novembro não tem o dia 30, por isso as duas barras parecem menores. Isso é o tipo de coisa que engana quem olha o gráfico sem ler o eixo.

![Gráfico gerado pelo Assistant](../images/08b-assistente-grafico.png)

## 3 · Explicação de uma célula do `03_silver` (explicação)

**Prompt** (com a célula 5 do `03_silver` selecionada):

> Explique o que a célula 5 deste notebook (03_silver, funções tipar e deduplicar e o laço da quarentena) faz, passo a passo, para alguém de almoxarifado que não programa. Não altere o notebook.

**O que ele fez:** usou a metáfora de recebimento de material sem eu sugerir. "Tipar" virou conferir a nota fiscal, "deduplicar" virou descartar a segunda via do documento, e o laço virou inspeção com quarentena. A explicação está correta e serviria para um comprador ou um almoxarife entender o que acontece com o arquivo do ERP.

A parte mais útil veio no fim: **"Dois pontos de atenção que encontrei lendo o código"**. Os dois são procedentes:

1. **A quarentena guarda o valor já convertido, não o original.** Se a quantidade veio como `"15O"` (letra O), o `try_cast` vira nulo e a quarentena registra o nulo. Dá para saber qual regra falhou, mas não o que estava escrito no arquivo.
2. **Chave ilegível pode sumir antes da inspeção.** Se o código do registro não converter, ele vira nulo. Na deduplicação, todas as linhas com chave nula de uma tabela caem no mesmo grupo e só uma sobrevive. As outras são descartadas como "segunda via" sem passar pela quarentena.

Nos dados deste desafio isso não acontece (zero linhas em quarentena, nenhuma chave nula). Mesmo assim são falhas reais, e eu não tinha visto. A correção é guardar a linha bruta (`_linha_bronze`) antes de tipar e separar chave nula para a quarentena antes do `row_number`. Ficou como pendência em [PENDENCIAS.md](../PENDENCIAS.md), porque mexer na silver agora pediria rodar o pipeline inteiro de novo.

![Explicação](../images/09-assistente-explicacao.png)

## 4 · Erro proposital (diagnóstico e correção)

A última célula tinha dois erros de propósito:

```python
display(mov.filter("tipo_movimento = 'SAIDA'").groupBy("classe_abc").agg(F.summ("qtd").alias("consumo")))
```

Rodei, apareceu `AttributeError: module 'pyspark.sql.functions' has no attribute 'summ'` e cliquei em **Diagnose error**, sem escrever nada.

**O que ele fez:** abriu um `/fix` na célula 9, listou as colunas reais de `silver_movimentos`, trocou `F.summ` por `F.sum` **e** `qtd` por `quantidade`, executou e mostrou o resultado: A 193.465,111; B 233.205,838; C 262.723,228. O segundo erro ainda não tinha aparecido, porque o Spark parou no primeiro. Ele explicou que *"would have been the next error once the function name was corrected"*. Também avisou que a única outra mudança foi o título que ele deu à célula.

A resposta veio em inglês: o botão não leva prompt, e o idioma da interface do workspace é inglês.

![Correção](../images/10-assistente-correcao.png)

---

## O que tirei disso

- **Contexto é tudo.** Ele acertou os nomes das colunas porque consultou o esquema das tabelas, não porque adivinhou. Nas duas gerações, a primeira coisa que fez foi "Inspect silver tables schema".
- **Ele é agente, então diga onde.** Sem a frase "coloque na célula N", ele decide sozinho onde escrever. O diff com aceitar/rejeitar por célula torna isso seguro.
- **Revisar continua sendo meu trabalho.** O código da interação 1 estava certo, mas ignorou o widget de data de referência que o projeto já tinha. O Assistant não erra por falta de sintaxe; erra por não conhecer a convenção do projeto.
- **A melhor contribuição foi a revisão, não a geração.** Os dois problemas da quarentena (interação 3) valem mais que as 77 linhas geradas.
- **O CI pegou o que o Databricks salvou.** O primeiro commit feito pelo Git folder reprovou no ruff (`W292`, sem quebra de linha no fim do `.py`). Não foi erro do Assistant, é como o Git folder grava o arquivo. Liberei o `W292` só para `notebooks/*.py` e o PR passou ([ADR-003](decisions/ADR-003-azure-devops.md)).

## Configuração conferida

- **Assistant / Genie Code:** ligado por padrão em workspace Premium. Nenhuma configuração mudada.
- **Recursos de IA de parceiros:** ligados por padrão ([Partner-powered AI features](https://learn.microsoft.com/azure/databricks/databricks-ai/partner-powered)). Brazil South fica fora dos limites de dados dos EUA/UE, então as requisições podem ser processadas fora da região. Os dados aqui são sintéticos, então mantive o padrão.
- **Custo:** o gasto que aparece é o do cluster ligado enquanto ele executa células (o tempo entra no teto de 2 h). Se houver cobrança própria do Genie Code, ela aparece na análise de custo do dia seguinte, filtrada pela tag `desafio = 03` (pendência em [PENDENCIAS.md](../PENDENCIAS.md)).
