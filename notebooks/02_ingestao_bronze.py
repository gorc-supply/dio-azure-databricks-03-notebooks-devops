# Databricks notebook source
# MAGIC %md
# MAGIC # 02 · Ingestão bronze
# MAGIC
# MAGIC Lê os quatro `.txt` que importei no volume do Unity Catalog e grava cada um como tabela **Delta** bronze,
# MAGIC do jeito que chegou (tudo texto), mais três colunas de metadado de carga:
# MAGIC
# MAGIC | Coluna | O que guarda |
# MAGIC |---|---|
# MAGIC | `_arquivo_origem` | caminho do arquivo no volume (rastreabilidade linha → arquivo) |
# MAGIC | `_ingerido_em` | quando o Databricks leu a linha |
# MAGIC | `_lote` | identificador da execução (vem do job ou do `99_orquestracao`; "manual" no uso interativo) |
# MAGIC
# MAGIC As colunas `_run_id`, `_carregado_em_utc` e `_arquivo_raw` já vinham da bronze do Desafio 2 e foram mantidas:
# MAGIC é a linhagem da etapa anterior (ADF), e a desta etapa se soma a ela.
# MAGIC
# MAGIC É idempotente: rodar duas vezes sobrescreve a tabela com o mesmo conteúdo, sem duplicar linha.

# COMMAND ----------

# MAGIC %run ./01_utils

# COMMAND ----------

dbutils.widgets.text("lote", "manual", "Lote (id da execução)")
LOTE = dbutils.widgets.get("lote")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Arquivos disponíveis no volume

# COMMAND ----------

arquivos = [(f.name, f.size) for f in dbutils.fs.ls(PASTA_ARQUIVOS)]
display(spark.createDataFrame(arquivos, "arquivo string, bytes long"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Carga
# MAGIC Para cada tabela: lê como texto, padroniza os nomes de coluna, carimba o lote e grava Delta. No fim, confere a
# MAGIC contagem gravada contra a contagem de linhas do arquivo (sem o cabeçalho): se divergir, o notebook falha.

# COMMAND ----------

resumo = []
for tabela in TABELAS_ORIGEM:
    df = (padronizar_colunas(ler_txt(tabela))
          .withColumn("_ingerido_em", F.current_timestamp())
          .withColumn("_lote", F.lit(LOTE)))
    destino = gravar_delta(df, "bronze", tabela, f"Bronze de {tabela}: .txt do volume, tudo texto, com metadados de carga")
    linhas_arquivo = spark.read.text(f"{PASTA_ARQUIVOS}/{tabela}.txt").count() - 1
    linhas_tabela = spark.table(destino).count()
    resumo.append((tabela, linhas_arquivo, linhas_tabela, linhas_arquivo == linhas_tabela))

df_resumo = spark.createDataFrame(resumo, "tabela string, linhas_arquivo long, linhas_tabela long, confere boolean")
display(df_resumo)

# COMMAND ----------

divergentes = [r[0] for r in resumo if not r[3]]
assert not divergentes, f"Contagem divergente entre arquivo e tabela bronze: {divergentes}"

# COMMAND ----------

# MAGIC %md
# MAGIC ## Uma olhada na bronze
# MAGIC Tudo continua texto aqui. A coluna `quantidade` dos movimentos, por exemplo, ainda é `string`: quem converte é a silver.

# COMMAND ----------

display(spark.table(nome_tabela("bronze", "movimentos_estoque")).limit(5))

# COMMAND ----------

import json

dbutils.notebook.exit(json.dumps({"camada": "bronze", "lote": LOTE, "tabelas": {r[0]: r[2] for r in resumo}}))
