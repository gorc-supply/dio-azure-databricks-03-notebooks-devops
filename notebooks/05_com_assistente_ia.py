# Databricks notebook source
# MAGIC %md
# MAGIC # 05 · Construído com o Databricks Assistant
# MAGIC
# MAGIC Este notebook foi escrito **com** o Databricks Assistant (Genie Code), no próprio workspace. Cada bloco traz o
# MAGIC prompt que eu digitei, o código que o Assistant gerou e o que precisei corrigir. O registro completo, com prints,
# MAGIC está em `docs/assistente-ia.md`.
# MAGIC
# MAGIC | # | Pedido ao Assistant | Tipo |
# MAGIC |---|---|---|
# MAGIC | 1 | Cobertura de estoque por material em PySpark | geração de código |
# MAGIC | 2 | Gráfico do consumo mensal por classe ABC | geração de código + visualização |
# MAGIC | 3 | Explicar a célula de tipagem/deduplicação/quarentena do `03_silver` | explicação |
# MAGIC | 4 | Corrigir um erro proposital | diagnóstico e correção |
# MAGIC
# MAGIC Os dados são sintéticos (mesma semente do Desafio 2).

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1 · Cobertura de estoque por material
# MAGIC **Prompt:** "Usando as tabelas silver_materiais e silver_movimentos do schema almoxarifado, gere código PySpark que
# MAGIC calcule, por material, o consumo médio diário das SAIDAS nos últimos 90 dias e a cobertura do ponto de pedido em
# MAGIC dias (ponto_pedido dividido pelo consumo médio diário). Ordene pelos materiais com menor cobertura."

# COMMAND ----------

# DBTITLE 1,Cobertura de estoque por material
from pyspark.sql import functions as F

JANELA_DIAS = 90

materiais = spark.table(nome_tabela("silver", "materiais"))
movimentos = spark.table(nome_tabela("silver", "movimentos"))

# Data de referência = último dia com movimento (dados sintéticos; troque por F.current_date() em produção)
data_ref = movimentos.agg(F.max("data").alias("data_ref"))

# Saídas dos últimos 90 dias (data_ref - 89 até data_ref, inclusive)
saidas_90d = (
    movimentos
    .filter(F.col("tipo_movimento") == "SAIDA")
    .crossJoin(data_ref)
    .filter(F.col("data") > F.date_sub(F.col("data_ref"), JANELA_DIAS))
    .groupBy("id_material")
    .agg(F.sum("quantidade").alias("consumo_90d"))
)

# Consumo médio diário = total / 90 dias corridos (dias sem saída contam como zero)
cobertura = (
    materiais
    .select("id_material", "cod_material", "descricao", "unidade", "classe_abc", "ponto_pedido")
    .join(saidas_90d, "id_material", "left")
    .withColumn("consumo_90d", F.coalesce(F.col("consumo_90d"), F.lit(0)))
    .withColumn("consumo_medio_diario", F.round(F.col("consumo_90d") / F.lit(JANELA_DIAS), 3))
    .withColumn(
        "cobertura_pp_dias",
        F.when(F.col("consumo_90d") > 0,
               F.round(F.col("ponto_pedido") / (F.col("consumo_90d") / F.lit(JANELA_DIAS)), 1))
    )  # nulo = sem consumo no período (cobertura indefinida)
    .orderBy(F.col("cobertura_pp_dias").asc_nulls_last(), "cod_material")
)

display(cobertura)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2 · Consumo mensal por classe ABC
# MAGIC **Prompt:** "Crie um gráfico de barras empilhadas do consumo mensal (quantidade das SAIDAS) por classe_abc a partir
# MAGIC de silver_movimentos, com matplotlib, mês no eixo X."

# COMMAND ----------

# DBTITLE 1,Consumo mensal por classe ABC (barras empilhadas)
import matplotlib.pyplot as plt
from pyspark.sql import functions as F

movimentos = spark.table(nome_tabela("silver", "movimentos"))

# Consumo mensal = soma da quantidade das SAIDAS por mês e classe ABC
consumo_mensal = (
    movimentos
    .filter(F.col("tipo_movimento") == "SAIDA")
    .withColumn("mes", F.date_format(F.col("data"), "yyyy-MM"))
    .groupBy("mes", "classe_abc")
    .agg(F.sum("quantidade").cast("double").alias("consumo"))
)

# Pivot: meses nas linhas, classes nas colunas (ordem A, B, C)
pdf = (
    consumo_mensal.toPandas()
    .pivot(index="mes", columns="classe_abc", values="consumo")
    .fillna(0)
    .sort_index()
)
pdf = pdf[sorted(pdf.columns)]

cores = {"A": "#d62728", "B": "#ff7f0e", "C": "#1f77b4"}
fig, ax = plt.subplots(figsize=(10, 5))
base = None
for classe in pdf.columns:
    ax.bar(pdf.index, pdf[classe], bottom=base, label=f"Classe {classe}", color=cores.get(classe))
    base = pdf[classe] if base is None else base + pdf[classe]

ax.set_title("Consumo mensal (SAIDAS) por classe ABC")
ax.set_xlabel("Mês")
ax.set_ylabel("Quantidade consumida")
ax.legend(title="Classe ABC")
ax.grid(axis="y", alpha=0.3)
plt.tight_layout()
plt.show()

display(pdf.reset_index())

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3 · Explicação de uma célula do 03_silver
# MAGIC **Prompt (no painel do Assistant, com a célula selecionada):** "Explique o que esta célula faz, passo a passo, para
# MAGIC alguém de almoxarifado que não programa." A resposta resumida está em `docs/assistente-ia.md`.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4 · Erro proposital e correção
# MAGIC A célula abaixo tem dois erros de propósito: o nome de uma coluna que não existe (`qtd`) e a função de agregação
# MAGIC escrita errado. Rodei, deixei o erro aparecer e pedi **Diagnose error** ao Assistant.

# COMMAND ----------

# DBTITLE 1,Consumo por classe ABC
from pyspark.sql import functions as F

mov = spark.table(nome_tabela("silver", "movimentos"))
display(mov.filter("tipo_movimento = 'SAIDA'").groupBy("classe_abc").agg(F.sum("quantidade").alias("consumo")))