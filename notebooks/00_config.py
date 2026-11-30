# Databricks notebook source
# MAGIC %md
# MAGIC # 00 · Configuração
# MAGIC
# MAGIC Este notebook não processa nada: ele só define **onde** os dados moram e **qual data** serve de referência.
# MAGIC Os outros notebooks o chamam com `%run ./00_config`, então mudar o catálogo ou a data aqui muda a cadeia inteira.
# MAGIC
# MAGIC | Widget | Para que serve | Padrão |
# MAGIC |---|---|---|
# MAGIC | `catalogo` | catálogo do Unity Catalog | vazio = catálogo padrão do workspace |
# MAGIC | `schema` | schema das tabelas bronze, silver e gold | `almoxarifado` |
# MAGIC | `volume` | volume onde os `.txt` foram importados | `arquivos` |
# MAGIC | `data_referencia` | "hoje" da análise (os dados sintéticos param em 29/11/2026) | `2026-11-29` |
# MAGIC
# MAGIC Por que widgets e não valores fixos: o mesmo notebook roda no Git folder (desenvolvimento), no job do bundle
# MAGIC (implantado pelo CD) e chamado pelo `99_orquestracao`, cada um passando os seus parâmetros. Segredo nenhum
# MAGIC mora aqui: o acesso aos dados é controlado pelo Unity Catalog, não por chave em célula.

# COMMAND ----------

dbutils.widgets.text("catalogo", "", "Catálogo (vazio = padrão)")
dbutils.widgets.text("schema", "almoxarifado", "Schema")
dbutils.widgets.text("volume", "arquivos", "Volume")
dbutils.widgets.text("data_referencia", "2026-11-29", "Data de referência")

# COMMAND ----------

import os
import sys

CATALOGO = dbutils.widgets.get("catalogo").strip() or spark.sql("SELECT current_catalog()").first()[0]
SCHEMA = dbutils.widgets.get("schema").strip()
VOLUME = dbutils.widgets.get("volume").strip()
DATA_REFERENCIA = dbutils.widgets.get("data_referencia").strip()

PASTA_ARQUIVOS = f"/Volumes/{CATALOGO}/{SCHEMA}/{VOLUME}/bronze"
TABELAS_ORIGEM = ["materiais", "fornecedores", "pedidos_compra", "movimentos_estoque"]
CHAVES = {
    "materiais": ["id_material"],
    "fornecedores": ["id_fornecedor"],
    "pedidos_compra": ["id_pedido_item"],
    "movimentos_estoque": ["id_movimento"],
}
JANELA_CONSUMO_DIAS = 90  # os movimentos sintéticos cobrem os 90 dias anteriores à data de referência


def nome_tabela(camada: str, tabela: str) -> str:
    """bronze_materiais -> `catalogo`.`almoxarifado`.`bronze_materiais` (crases por causa de hífen no catálogo)."""
    return f"`{CATALOGO}`.`{SCHEMA}`.`{camada}_{tabela}`"


# Código reaproveitável fora do notebook: src/almox_utils (testado no CI com pytest).
# No Git folder e no bundle, a pasta src/ fica um nível acima de notebooks/.
_raiz = os.path.abspath(os.path.join(os.getcwd(), ".."))
if os.path.isdir(os.path.join(_raiz, "src")) and os.path.join(_raiz, "src") not in sys.path:
    sys.path.insert(0, os.path.join(_raiz, "src"))

print(f"Catálogo: {CATALOGO} | schema: {SCHEMA} | volume: {VOLUME} | data de referência: {DATA_REFERENCIA}")
print(f"Arquivos de entrada: {PASTA_ARQUIVOS}")
