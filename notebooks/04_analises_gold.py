# Databricks notebook source
# MAGIC %md
# MAGIC # 04 · Análises gold do almoxarifado
# MAGIC
# MAGIC Perguntas que eu fazia no almoxarifado e no MRP, agora respondidas em cima da silver:
# MAGIC
# MAGIC 1. **Quanto cada material consome por dia, de verdade?** (consumo médio a partir das saídas)
# MAGIC 2. **O ponto de pedido aguenta o lead time?** (cobertura em dias de consumo real × lead time)
# MAGIC 3. **O lead time cadastrado do fornecedor bate com o que ele confirma no pedido?**
# MAGIC 4. **Quais itens de pedido já nasceram atrasados** em relação ao cadastro, e quais ainda estão a receber?
# MAGIC 5. **A classe ABC do cadastro ainda vale?** (reclassificação pelo valor de consumo real)
# MAGIC
# MAGIC > **Os números são de dados sintéticos** (gerador com semente fixa do Desafio 2). Eles mostram o método, não a
# MAGIC > realidade de nenhuma empresa.
# MAGIC
# MAGIC **Duas limitações do extrato, assumidas de propósito:** o ERP fictício não traz saldo de estoque nem data de
# MAGIC recebimento real. Por isso a cobertura é medida sobre o **ponto de pedido** (o estoque no momento em que o MRP
# MAGIC dispara a compra) e o lead time "real" é o **confirmado no pedido** (entrega prevista − emissão).

# COMMAND ----------

# MAGIC %run ./01_utils

# COMMAND ----------

# MAGIC %md
# MAGIC ## Filtros
# MAGIC Os widgets no topo filtram tudo o que aparece abaixo. Mudou o widget, a análise reexecuta.
# MAGIC - **Período**: janela de consumo (movimentos) e de emissão (pedidos). Padrão: os 90 dias até a data de referência.
# MAGIC - **Classe ABC (cadastro)**: olha só os materiais de uma classe.
# MAGIC - **Fornecedor**: restringe a parte de lead time e pedidos.

# COMMAND ----------

import datetime as dt
import math

ref = dt.date.fromisoformat(DATA_REFERENCIA)
fornecedores_lista = [r[0] for r in spark.table(nome_tabela("silver", "fornecedores"))
                      .select("cod_fornecedor").orderBy("cod_fornecedor").collect()]

dbutils.widgets.text("data_inicio", str(ref - dt.timedelta(days=JANELA_CONSUMO_DIAS - 1)), "Período: início")
dbutils.widgets.text("data_fim", str(ref), "Período: fim")
dbutils.widgets.dropdown("classe_abc", "Todas", ["Todas", "A", "B", "C"], "Classe ABC (cadastro)")
dbutils.widgets.dropdown("fornecedor", "Todos", ["Todos"] + fornecedores_lista, "Fornecedor")

DATA_INICIO = dt.date.fromisoformat(dbutils.widgets.get("data_inicio"))
DATA_FIM = dt.date.fromisoformat(dbutils.widgets.get("data_fim"))
CLASSE = dbutils.widgets.get("classe_abc")
FORNECEDOR = dbutils.widgets.get("fornecedor")
DIAS = (DATA_FIM - DATA_INICIO).days + 1
assert DIAS > 0, "data_fim precisa ser maior ou igual a data_inicio"
print(f"Período {DATA_INICIO} a {DATA_FIM} ({DIAS} dias) | classe {CLASSE} | fornecedor {FORNECEDOR}")

# COMMAND ----------

materiais = spark.table(nome_tabela("silver", "materiais"))
if CLASSE != "Todas":
    materiais = materiais.filter(F.col("classe_abc") == CLASSE)

movimentos = (spark.table(nome_tabela("silver", "movimentos"))
              .filter(F.col("data").between(F.lit(DATA_INICIO), F.lit(DATA_FIM)))
              .join(materiais.select("id_material"), "id_material", "inner"))

pedidos = (spark.table(nome_tabela("silver", "pedidos"))
           .filter(F.col("data_emissao").between(F.lit(DATA_INICIO), F.lit(DATA_FIM)))
           .join(materiais.select("id_material"), "id_material", "inner"))
if FORNECEDOR != "Todos":
    pedidos = pedidos.filter(F.col("cod_fornecedor") == FORNECEDOR)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1 · Consumo médio diário por material
# MAGIC Consumo = soma das **saídas** no período ÷ dias do período (entradas e ajustes não são consumo). O preço médio vem
# MAGIC dos pedidos de compra do material (todos os períodos, para não zerar o valor de quem não comprou na janela).

# COMMAND ----------

preco_medio = (spark.table(nome_tabela("silver", "pedidos"))
               .groupBy("id_material")
               .agg((F.sum("valor_item") / F.sum("quantidade")).cast("decimal(18,4)").alias("preco_medio")))

consumo = (materiais.select("id_material", "cod_material", "descricao", "unidade", "classe_abc",
                            "ponto_pedido", "estoque_seguranca")
           .join(movimentos.filter("tipo_movimento = 'SAIDA'").groupBy("id_material")
                 .agg(F.sum("quantidade").alias("consumo_total")), "id_material", "left")
           .join(preco_medio, "id_material", "left")
           .fillna({"consumo_total": 0})
           .withColumn("consumo_medio_diario", F.round(F.col("consumo_total") / F.lit(DIAS), 3))
           .withColumn("valor_consumo", F.round(F.col("consumo_total") * F.col("preco_medio"), 2)))

display(consumo.orderBy(F.desc("valor_consumo")).select(
    "cod_material", "descricao", "unidade", "classe_abc", "consumo_total", "consumo_medio_diario",
    "preco_medio", "valor_consumo"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2 · Cobertura do ponto de pedido em dias de consumo real
# MAGIC **Pergunta de MRP:** quando o saldo cai até o ponto de pedido e a compra é disparada, esse saldo aguenta até o
# MAGIC material chegar?
# MAGIC
# MAGIC - `cobertura_pp_dias` = ponto de pedido ÷ consumo médio diário real
# MAGIC - `lead_time_dias` = média do lead time **confirmado** nos pedidos do material (sem pedido, uso o cadastro médio)
# MAGIC - `status`: a mesma regra de `almox_utils.status_cobertura` (testada no CI), aplicada aqui como UDF. É o exemplo
# MAGIC   de código reaproveitado fora do notebook.

# COMMAND ----------

from pyspark import cloudpickle
from pyspark.sql.types import StringType

import almox_utils
from almox_utils import status_cobertura

# Os workers Python do Spark não herdam o sys.path do driver: o módulo vai serializado junto com a UDF.
cloudpickle.register_pickle_by_value(almox_utils)

udf_status = F.udf(lambda cob, lt: status_cobertura(math.inf if cob is None else float(cob), float(lt or 0)),
                   StringType())

lead_por_material = (spark.table(nome_tabela("silver", "pedidos")).groupBy("id_material")
                     .agg(F.round(F.avg("lead_time_confirmado_dias"), 1).alias("lead_time_dias")))
lead_medio_cadastro = spark.table(nome_tabela("silver", "fornecedores")).agg(F.avg("lead_time_medio_dias")).first()[0]

cobertura = (consumo.join(lead_por_material, "id_material", "left")
             .fillna({"lead_time_dias": float(lead_medio_cadastro)})
             .withColumn("cobertura_pp_dias", F.when(F.col("consumo_medio_diario") > 0,
                         F.round(F.col("ponto_pedido") / F.col("consumo_medio_diario"), 1)))
             .withColumn("cobertura_seguranca_dias", F.when(F.col("consumo_medio_diario") > 0,
                         F.round(F.col("estoque_seguranca") / F.col("consumo_medio_diario"), 1)))
             .withColumn("status", udf_status("cobertura_pp_dias", "lead_time_dias")))

resumo_cobertura = (cobertura.groupBy("classe_abc", "status").count()
                    .groupBy("classe_abc").pivot("status").sum("count").fillna(0).orderBy("classe_abc"))
display(resumo_cobertura)

# COMMAND ----------

# MAGIC %md
# MAGIC Os materiais em **risco de ruptura** são os que pedem revisão do ponto de pedido primeiro (ordenados pelo valor de
# MAGIC consumo: o A em risco dói mais que o C).

# COMMAND ----------

display(cobertura.filter("status = 'RISCO DE RUPTURA'").orderBy(F.desc("valor_consumo")).select(
    "cod_material", "descricao", "classe_abc", "ponto_pedido", "consumo_medio_diario", "cobertura_pp_dias",
    "lead_time_dias", "valor_consumo").limit(20))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3 · Lead time confirmado × cadastrado, por fornecedor
# MAGIC O MRP planta a data de necessidade usando o lead time **do cadastro**. Se o fornecedor confirma sistematicamente
# MAGIC mais dias, o plano já nasce atrasado. `desvio_medio_dias` positivo = fornecedor mais lento que o cadastro.

# COMMAND ----------

lead_fornecedor = (pedidos.groupBy("cod_fornecedor", "razao_social", "uf")
                   .agg(F.count("*").alias("itens"),
                        F.first("lead_time_medio_dias").alias("lead_time_cadastrado"),
                        F.round(F.avg("lead_time_confirmado_dias"), 1).alias("lead_time_confirmado_medio"),
                        F.round(F.avg(F.col("lead_time_confirmado_dias") - F.col("lead_time_medio_dias")), 1)
                        .alias("desvio_medio_dias"),
                        F.round(100 * F.avg((F.col("lead_time_confirmado_dias") > F.col("lead_time_medio_dias"))
                                            .cast("int")), 1).alias("pct_itens_acima_do_cadastro"))
                   .orderBy(F.desc("desvio_medio_dias")))
display(lead_fornecedor)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4 · Itens de pedido atrasados
# MAGIC Sem data de recebimento no extrato, "atraso" aqui tem duas leituras honestas:
# MAGIC - **atraso contratado**: a entrega confirmada ficou além de `emissão + lead time cadastrado`;
# MAGIC - **situação**: `A RECEBER` se a entrega prevista é depois da data de referência, `VENCIDO` se já passou
# MAGIC   (no ERP real, o vencido sem entrada de mercadoria é o que o comprador precisa cobrar).

# COMMAND ----------

atrasados = (pedidos
             .withColumn("dias_alem_do_cadastro", F.col("lead_time_confirmado_dias") - F.col("lead_time_medio_dias"))
             .filter("dias_alem_do_cadastro > 0")
             .withColumn("situacao", F.when(F.col("data_entrega_prevista") > F.lit(DATA_FIM), "A RECEBER")
                         .otherwise("VENCIDO"))
             .select("pedido", "item", "cod_fornecedor", "razao_social", "cod_material", "descricao", "classe_abc",
                     "data_emissao", "data_entrega_prevista", "lead_time_medio_dias", "lead_time_confirmado_dias",
                     "dias_alem_do_cadastro", "situacao", "valor_item"))

display(atrasados.groupBy("situacao", "dias_alem_do_cadastro").agg(F.count("*").alias("itens"),
        F.round(F.sum("valor_item"), 2).alias("valor")).orderBy("situacao", "dias_alem_do_cadastro"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5 · Reclassificação ABC pelo consumo real
# MAGIC A classe do cadastro foi calculada com consumo **estimado**. Aqui recalculo pelo valor de consumo **real** do
# MAGIC período, com a curva 80/15/5 de `almox_utils.classificar_abc` (a mesma função dos testes). A matriz mostra quantos
# MAGIC materiais mudariam de classe: linha = cadastro, coluna = consumo real.

# COMMAND ----------

from almox_utils import classificar_abc

valores = {r["id_material"]: float(r["valor_consumo"] or 0) for r in consumo.select("id_material", "valor_consumo").collect()}
abc_real = spark.createDataFrame(list(classificar_abc(valores).items()), "id_material int, classe_abc_real string")

reclass = (cobertura.join(abc_real, "id_material", "left")
           .withColumnRenamed("classe_abc", "classe_abc_cadastro")
           .withColumn("mudou", F.col("classe_abc_cadastro") != F.col("classe_abc_real")))

display(reclass.groupBy("classe_abc_cadastro").pivot("classe_abc_real", ["A", "B", "C"]).count()
        .fillna(0).orderBy("classe_abc_cadastro"))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Visualização nativa: consumo mensal por classe ABC
# MAGIC Gráfico de barras empilhadas configurado na própria saída do `display` (aba **Visualização**): eixo X = mês,
# MAGIC Y = valor consumido, cor = classe ABC do cadastro.

# COMMAND ----------

consumo_mensal = (movimentos.filter("tipo_movimento = 'SAIDA'")
                  .join(preco_medio, "id_material", "left")
                  .groupBy(F.date_format("data", "yyyy-MM").alias("mes"), "classe_abc")
                  .agg(F.round(F.sum(F.col("quantidade") * F.col("preco_medio")), 2).alias("valor_consumo"),
                       F.round(F.sum("quantidade"), 0).alias("quantidade"))
                  .orderBy("mes", "classe_abc"))
display(consumo_mensal)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Visualização em matplotlib: curva de Pareto do consumo real
# MAGIC A curva mostra quantos materiais concentram o valor consumido. A linha tracejada marca os 80%.

# COMMAND ----------

import matplotlib.pyplot as plt

serie = sorted(valores.values(), reverse=True)
total = sum(serie) or 1.0
acumulado, soma = [], 0.0
for v in serie:
    soma += v
    acumulado.append(100 * soma / total)
x = [100 * (i + 1) / len(serie) for i in range(len(serie))]
n_a = sum(1 for c in classificar_abc(valores).values() if c == "A")

fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(x, acumulado, color="#1f6feb", linewidth=2)
ax.axhline(80, color="#888", linestyle="--", linewidth=1)
ax.axvline(100 * n_a / len(serie), color="#d29922", linestyle=":", linewidth=1)
ax.set_xlabel("% dos materiais (ordenados pelo valor consumido)")
ax.set_ylabel("% acumulado do valor consumido")
ax.set_title(f"Pareto do consumo real ({DATA_INICIO} a {DATA_FIM}) · {n_a} materiais formam a classe A")
ax.set_ylim(0, 101)
ax.grid(alpha=0.3)
plt.tight_layout()
plt.show()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Gravação das tabelas gold
# MAGIC As gold ficam com o recorte dos widgets da execução (o job roda com os padrões: 90 dias, todas as classes,
# MAGIC todos os fornecedores). É dessas tabelas que um Power BI ou um painel SQL leria.

# COMMAND ----------

gold = {
    "consumo_material": consumo,
    "cobertura": cobertura.drop("unidade"),
    "lead_time_fornecedor": lead_fornecedor,
    "pedidos_atrasados": atrasados,
    "abc_reclassificacao": reclass.select("id_material", "cod_material", "descricao", "classe_abc_cadastro",
                                          "classe_abc_real", "mudou", "valor_consumo"),
    "consumo_mensal_abc": consumo_mensal,
}
for nome, df in gold.items():
    gravar_delta(df.withColumn("_periodo", F.lit(f"{DATA_INICIO}..{DATA_FIM}")), "gold", nome,
                 f"Gold {nome}: dados sintéticos, período {DATA_INICIO} a {DATA_FIM}")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Números-resumo desta execução (dados sintéticos)

# COMMAND ----------

import json

resumo = {
    "periodo": f"{DATA_INICIO}..{DATA_FIM}",
    "materiais": consumo.count(),
    "risco_ruptura": cobertura.filter("status = 'RISCO DE RUPTURA'").count(),
    "sem_consumo": cobertura.filter("status = 'SEM CONSUMO'").count(),
    "itens_pedido": pedidos.count(),
    "itens_alem_do_cadastro": atrasados.count(),
    "materiais_que_mudam_de_classe": reclass.filter("mudou").count(),
}
print(json.dumps(resumo, indent=2, ensure_ascii=False))
dbutils.notebook.exit(json.dumps({"camada": "gold", **resumo}))
