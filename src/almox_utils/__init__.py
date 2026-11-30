"""Funções puras do almoxarifado, reaproveitadas pelos notebooks e testadas no CI (sem Spark).

Os notebooks importam daqui (o Git folder e o bundle colocam `src/` no sys.path). As funções recebem e
devolvem tipos simples do Python, então o `pytest` roda no agente de CI sem cluster e sem PySpark.
"""
from .colunas import normalizar_colunas, normalizar_nome_coluna
from .metricas import (
    classificar_abc,
    cobertura_dias,
    consumo_medio_diario,
    desvio_lead_time,
    status_cobertura,
)
from .qualidade import REGRAS_PADRAO, RegraQualidade, avaliar_regras

__all__ = [
    "normalizar_nome_coluna",
    "normalizar_colunas",
    "RegraQualidade",
    "REGRAS_PADRAO",
    "avaliar_regras",
    "classificar_abc",
    "cobertura_dias",
    "consumo_medio_diario",
    "desvio_lead_time",
    "status_cobertura",
]
