# Databricks notebook source
# MAGIC %md
# MAGIC # 99 · Orquestração
# MAGIC
# MAGIC Roda a cadeia bronze → silver → gold com `dbutils.notebook.run`, passando os parâmetros de cada etapa.
# MAGIC É este notebook que o job do Asset Bundle executa (num job cluster Single Node).
# MAGIC
# MAGIC **`%run` × `dbutils.notebook.run`**, que é a diferença que mais confunde no começo:
# MAGIC
# MAGIC | | `%run ./00_config` | `dbutils.notebook.run("./02_ingestao_bronze", ...)` |
# MAGIC |---|---|---|
# MAGIC | Onde roda | no mesmo contexto: variáveis e funções passam a existir aqui | num contexto separado, como um "subprograma" |
# MAGIC | Parâmetros | herda os widgets | recebe um dicionário de argumentos |
# MAGIC | Retorno | nada | o texto do `dbutils.notebook.exit` (aqui, JSON) |
# MAGIC | Uso típico | configuração e biblioteca de funções | encadear etapas, repetir com outros parâmetros, tratar falha |

# COMMAND ----------

import datetime as dt
import json

dbutils.widgets.text("catalogo", "", "Catálogo (vazio = padrão)")
dbutils.widgets.text("schema", "almoxarifado", "Schema")
dbutils.widgets.text("volume", "arquivos", "Volume")
dbutils.widgets.text("data_referencia", "2026-11-29", "Data de referência")
dbutils.widgets.text("lote", "", "Lote (vazio = gera um)")

params = {k: dbutils.widgets.get(k) for k in ["catalogo", "schema", "volume", "data_referencia"]}
lote = dbutils.widgets.get("lote") or "orq-" + dt.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
print(f"Lote {lote} | parâmetros {params}")

# COMMAND ----------

etapas = [
    ("./02_ingestao_bronze", {**params, "lote": lote}),
    ("./03_silver", params),
    ("./04_analises_gold", params),
]
resultados = []
for caminho, argumentos in etapas:
    inicio = dt.datetime.utcnow()
    saida = dbutils.notebook.run(caminho, 1800, argumentos)  # 30 min por etapa; falha propaga e derruba o job
    resultados.append({"etapa": caminho, "segundos": round((dt.datetime.utcnow() - inicio).total_seconds(), 1),
                       "saida": json.loads(saida)})
    print(f"{caminho}: OK em {resultados[-1]['segundos']} s")

# COMMAND ----------

display(spark.createDataFrame([(r["etapa"], r["segundos"], json.dumps(r["saida"], ensure_ascii=False))
                               for r in resultados], "etapa string, segundos double, saida string"))

# COMMAND ----------

dbutils.notebook.exit(json.dumps({"lote": lote, "etapas": resultados}, ensure_ascii=False))
