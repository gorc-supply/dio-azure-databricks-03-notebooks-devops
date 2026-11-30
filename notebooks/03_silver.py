# Databricks notebook source
# MAGIC %md
# MAGIC # 03 · Silver: tipagem, deduplicação, qualidade e joins
# MAGIC
# MAGIC A bronze guarda o arquivo como veio. A silver é onde o dado passa a "valer" para análise:
# MAGIC
# MAGIC 1. **Tipagem**: texto vira inteiro, decimal e data. Valor que não converte vira nulo e é pego pela regra de qualidade.
# MAGIC 2. **Deduplicação**: se a mesma chave aparecer duas vezes (reenvio de arquivo, por exemplo), fica a versão com
# MAGIC    `data_atualizacao` mais recente. Nos dados sintéticos não há duplicata, mas a regra fica para a próxima carga.
# MAGIC 3. **Qualidade**: as regras de `src/almox_utils/qualidade.py` (as mesmas que o CI testa). Linha que quebra regra
# MAGIC    bloqueante vai para `silver_quarentena`, não para a silver.
# MAGIC 4. **Joins**: movimentos e pedidos ganham descrição, classe ABC e fornecedor, prontos para a gold.

# COMMAND ----------

# MAGIC %run ./01_utils

# COMMAND ----------

from pyspark.sql import Window

TIPOS = {
    "materiais": {"id_material": "int", "ponto_pedido": "int", "estoque_seguranca": "int",
                  "data_atualizacao": "timestamp"},
    "fornecedores": {"id_fornecedor": "int", "lead_time_medio_dias": "int", "data_atualizacao": "timestamp"},
    "pedidos_compra": {"id_pedido_item": "int", "pedido": "bigint", "item": "int", "id_material": "int",
                       "id_fornecedor": "int", "quantidade": "decimal(18,3)", "preco_unitario": "decimal(18,4)",
                       "data_emissao": "date", "data_entrega_prevista": "date", "data_atualizacao": "timestamp"},
    "movimentos_estoque": {"id_movimento": "int", "data_movimento": "timestamp", "id_material": "int",
                           "quantidade": "decimal(18,3)", "data_atualizacao": "timestamp"},
}

# COMMAND ----------

# MAGIC %md
# MAGIC ## Tipar, deduplicar e separar a quarentena
# MAGIC Esta é a célula mais densa do projeto. Em linguagem de almoxarifado: para cada tabela, ela confere a "nota fiscal"
# MAGIC (tipos), descarta a segunda via do mesmo documento (duplicata) e separa o que não passou na inspeção (quarentena).

# COMMAND ----------

def tipar(df, tabela):
    for coluna, tipo in TIPOS[tabela].items():
        df = df.withColumn(coluna, F.expr(f"try_cast({coluna} AS {tipo})"))
    return df


def deduplicar(df, tabela):
    janela = Window.partitionBy(*CHAVES[tabela]).orderBy(F.col("data_atualizacao").desc_nulls_last(),
                                                         F.col("_ingerido_em").desc())
    return (df.withColumn("_ordem", F.row_number().over(janela))
              .filter("_ordem = 1").drop("_ordem"))


silver, quarentena, auditoria = {}, [], []
for tabela in TABELAS_ORIGEM:
    bronze = spark.table(nome_tabela("bronze", tabela))
    tipado = deduplicar(tipar(bronze, tabela), tabela)
    marcado = marcar_qualidade(tipado, tabela)
    boas = marcado.filter(F.size("_violacoes") == 0).drop("_violacoes")
    ruins = (marcado.filter(F.size("_violacoes") > 0)
             .select(F.lit(tabela).alias("tabela"), F.to_json(F.struct(*tipado.columns)).alias("linha"),
                     "_violacoes", F.current_timestamp().alias("_quarentena_em")))
    silver[tabela] = boas
    quarentena.append(ruins)
    auditoria.append((tabela, bronze.count(), tipado.count(), boas.count()))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Resultado da inspeção
# MAGIC `duplicatas` = linhas da bronze − linhas depois de deduplicar; `quarentena` = linhas que quebraram regra bloqueante.

# COMMAND ----------

df_auditoria = (spark.createDataFrame(auditoria, "tabela string, bronze long, deduplicado long, silver long")
                .withColumn("duplicatas", F.col("bronze") - F.col("deduplicado"))
                .withColumn("quarentena", F.col("deduplicado") - F.col("silver")))
display(df_auditoria)

# COMMAND ----------

# MAGIC %md
# MAGIC Regras **não bloqueantes** só contam (exemplo: ponto de pedido menor que o estoque de segurança é estranho, mas
# MAGIC não impede o material de ser analisado).

# COMMAND ----------

from functools import reduce

violacoes = reduce(lambda a, b: a.unionByName(b), [
    contar_violacoes(tipar(spark.table(nome_tabela("bronze", t)), t), t).withColumn("tabela", F.lit(t))
    for t in TABELAS_ORIGEM])
display(violacoes.select("tabela", "regra", "violacoes"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Joins: o dado pronto para análise
# MAGIC - `silver_movimentos`: cada movimento com descrição, unidade e classe ABC do material.
# MAGIC - `silver_pedidos`: cada item de pedido com material, fornecedor, UF e o **lead time confirmado** (entrega prevista
# MAGIC   − emissão), que a gold compara com o lead time cadastrado do fornecedor.

# COMMAND ----------

mat = silver["materiais"].select("id_material", "cod_material", "descricao", "unidade", "classe_abc",
                                 "ponto_pedido", "estoque_seguranca")
forn = silver["fornecedores"].select("id_fornecedor", "cod_fornecedor", "razao_social", "uf", "lead_time_medio_dias")

movimentos = (silver["movimentos_estoque"].join(mat, "id_material", "left")
              .select("id_movimento", "data_movimento", F.to_date("data_movimento").alias("data"),
                      "id_material", "cod_material", "descricao", "unidade", "classe_abc",
                      "tipo_movimento", "quantidade", "centro_custo", "_lote"))

pedidos = (silver["pedidos_compra"].join(mat, "id_material", "left").join(forn, "id_fornecedor", "left")
           .withColumn("valor_item", F.col("quantidade") * F.col("preco_unitario"))
           .withColumn("lead_time_confirmado_dias", F.datediff("data_entrega_prevista", "data_emissao"))
           .select("id_pedido_item", "pedido", "item", "data_emissao", "data_entrega_prevista",
                   "id_material", "cod_material", "descricao", "classe_abc",
                   "id_fornecedor", "cod_fornecedor", "razao_social", "uf", "lead_time_medio_dias",
                   "lead_time_confirmado_dias", "quantidade", "preco_unitario", "valor_item", "_lote"))

# COMMAND ----------

gravados = {}
for tabela, df in [("materiais", silver["materiais"]), ("fornecedores", silver["fornecedores"]),
                   ("movimentos", movimentos), ("pedidos", pedidos)]:
    gravados[tabela] = gravar_delta(df, "silver", tabela, f"Silver de {tabela}: tipada, deduplicada e validada")
gravar_delta(reduce(lambda a, b: a.unionByName(b), quarentena), "silver", "quarentena",
             "Linhas que quebraram regra bloqueante, com o motivo")

display(spark.sql(f"SHOW TABLES IN `{CATALOGO}`.`{SCHEMA}`"))

# COMMAND ----------

import json

dbutils.notebook.exit(json.dumps({"camada": "silver",
                                  "tabelas": {t: spark.table(n).count() for t, n in gravados.items()},
                                  "quarentena": spark.table(nome_tabela("silver", "quarentena")).count()}))
