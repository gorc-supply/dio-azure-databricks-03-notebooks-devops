# Databricks notebook source
# MAGIC %md
# MAGIC # 01 · Funções reutilizáveis
# MAGIC
# MAGIC Funções que mais de um notebook usa: ler os `.txt` do volume, padronizar colunas, aplicar as regras de
# MAGIC qualidade e gravar Delta. Os notebooks de processamento fazem `%run ./01_utils` (que já roda o `00_config`).
# MAGIC
# MAGIC A parte que não depende de Spark (padronizar nomes, regras de qualidade, fórmulas de cobertura e ABC) mora em
# MAGIC `src/almox_utils/` e é importada aqui. Assim ela é testada pelo `pytest` no CI, sem cluster, e o notebook só
# MAGIC "embrulha" a regra para DataFrame.

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from almox_utils import normalizar_colunas
from almox_utils.qualidade import regras_da_tabela


def ler_txt(tabela: str) -> DataFrame:
    """Lê <tabela>.txt do volume como TEXTO (a tipagem é responsabilidade da silver).

    Layout herdado da bronze do Desafio 2: UTF-8 sem BOM, ';', cabeçalho, aspas '"' com escape '\\'
    (há descrições como `Disco de corte 7"`). Ler tudo como string evita que um valor malformado vire
    null em silêncio na ingestão: quem decide o que é inválido são as regras da silver.
    """
    caminho = f"{PASTA_ARQUIVOS}/{tabela}.txt"
    return (spark.read.format("csv")
            .option("header", True).option("sep", ";").option("encoding", "UTF-8")
            .option("quote", '"').option("escape", "\\").option("inferSchema", False)
            .load(caminho)
            .select("*", F.col("_metadata.file_path").alias("_arquivo_origem")))


def padronizar_colunas(df: DataFrame) -> DataFrame:
    """Aplica snake_case sem acento em todas as colunas (falha se duas colidirem)."""
    novos = normalizar_colunas(df.columns)
    return df.toDF(*novos)


def marcar_qualidade(df: DataFrame, tabela: str) -> DataFrame:
    """Adiciona `_violacoes` (array com o nome das regras bloqueantes que a linha quebrou)."""
    regras = [r for r in regras_da_tabela(tabela) if r.bloqueante]
    if not regras:
        return df.withColumn("_violacoes", F.array().cast("array<string>"))
    falhas = [F.when(~F.coalesce(F.expr(r.expressao), F.lit(False)), F.lit(r.nome)) for r in regras]
    return df.withColumn("_violacoes", F.filter(F.array(*falhas), lambda x: x.isNotNull()))


def contar_violacoes(df: DataFrame, tabela: str) -> DataFrame:
    """Uma linha por regra (inclusive as não bloqueantes) com quantas linhas a violaram."""
    linhas = [F.sum(F.when(~F.coalesce(F.expr(r.expressao), F.lit(False)), 1).otherwise(0)).alias(r.nome)
              for r in regras_da_tabela(tabela)]
    if not linhas:
        return spark.createDataFrame([], "regra string, violacoes long")
    larga = df.agg(*linhas)
    pares = ", ".join(f"'{c}', `{c}`" for c in larga.columns)
    return larga.selectExpr(f"stack({len(larga.columns)}, {pares}) AS (regra, violacoes)")


def gravar_delta(df: DataFrame, camada: str, tabela: str, comentario: str) -> str:
    """Grava (sobrescreve) uma tabela Delta gerenciada no Unity Catalog. Rodar de novo dá o mesmo resultado.

    Na primeira vez cria a tabela (saveAsTable). Nas seguintes troca só os dados com writeTo(...).overwrite(true),
    que é um INSERT OVERWRITE e pede apenas MODIFY. Assim eu (no notebook) e o service principal do pipeline
    (no job) regravamos as mesmas tabelas sem precisar ser donos delas (ADR-002).
    """
    destino = nome_tabela(camada, tabela)
    if spark.catalog.tableExists(destino.replace("`", "")):
        df.writeTo(destino).overwrite(F.lit(True))
    else:
        df.write.format("delta").saveAsTable(destino)
        spark.sql(f"COMMENT ON TABLE {destino} IS '{comentario.replace(chr(39), '')}'")
    return destino

print("Funções carregadas: ler_txt, padronizar_colunas, marcar_qualidade, contar_violacoes, gravar_delta")
