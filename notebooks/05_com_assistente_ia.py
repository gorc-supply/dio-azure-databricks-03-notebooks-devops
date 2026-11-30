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

# (célula preenchida pelo Assistant na sessão no workspace)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2 · Consumo mensal por classe ABC
# MAGIC **Prompt:** "Crie um gráfico de barras empilhadas do consumo mensal (quantidade das SAIDAS) por classe_abc a partir
# MAGIC de silver_movimentos, com matplotlib, mês no eixo X."

# COMMAND ----------

# (célula preenchida pelo Assistant na sessão no workspace)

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

from pyspark.sql import functions as F

mov = spark.table(nome_tabela("silver", "movimentos"))
display(mov.filter("tipo_movimento = 'SAIDA'").groupBy("classe_abc").agg(F.summ("qtd").alias("consumo")))
