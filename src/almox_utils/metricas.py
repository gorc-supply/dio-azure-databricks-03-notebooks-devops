"""Métricas de almoxarifado/MRP usadas no 04_analises_gold, em Python puro para o CI testar a regra.

No notebook, as mesmas fórmulas são escritas em PySpark (agregações por material). Aqui ficam a
definição e os casos-limite (consumo zero, divisão por zero, empates no ABC), que é onde análise de
estoque costuma errar.
"""
from __future__ import annotations

import math


def consumo_medio_diario(total_saidas: float, dias_janela: int) -> float:
    """Consumo médio diário = saídas da janela / dias da janela. Janela precisa ser positiva."""
    if dias_janela <= 0:
        raise ValueError("a janela de consumo precisa ter pelo menos 1 dia")
    return max(float(total_saidas), 0.0) / dias_janela


def cobertura_dias(estoque: float, consumo_diario: float) -> float:
    """Quantos dias um estoque aguenta no ritmo de consumo. Sem consumo = cobertura infinita."""
    if consumo_diario <= 0:
        return math.inf
    return max(float(estoque), 0.0) / consumo_diario


def status_cobertura(cobertura: float, lead_time_dias: float) -> str:
    """Compara a cobertura do ponto de pedido com o lead time do fornecedor.

    - "RISCO DE RUPTURA": o ponto de pedido acaba antes de o pedido chegar.
    - "JUSTO": cobre o lead time com folga menor que 20%.
    - "OK": cobre o lead time com folga.
    - "SEM CONSUMO": material parado na janela (candidato a obsoleto).
    """
    if math.isinf(cobertura):
        return "SEM CONSUMO"
    if cobertura < lead_time_dias:
        return "RISCO DE RUPTURA"
    if cobertura < lead_time_dias * 1.2:
        return "JUSTO"
    return "OK"


def desvio_lead_time(lead_time_confirmado: float, lead_time_cadastrado: float) -> float:
    """Dias que o fornecedor confirmou além (positivo) ou aquém (negativo) do cadastro."""
    return float(lead_time_confirmado) - float(lead_time_cadastrado)


def classificar_abc(valores: dict[str, float], corte_a: float = 0.8, corte_b: float = 0.95) -> dict[str, str]:
    """Curva ABC pelo valor acumulado (padrão 80/15/5).

    Ordena do maior para o menor valor; o item entra em A enquanto o acumulado ANTES dele for menor
    que o corte (assim o item que cruza os 80% ainda é A). Empate é desempatado pela chave, para o
    resultado ser determinístico. Valores negativos contam como zero.
    """
    if not 0 < corte_a < corte_b <= 1:
        raise ValueError("cortes inválidos: precisa 0 < corte_a < corte_b <= 1")
    itens = sorted(((k, max(float(v), 0.0)) for k, v in valores.items()), key=lambda kv: (-kv[1], kv[0]))
    total = sum(v for _, v in itens)
    if total == 0:
        return {k: "C" for k, _ in itens}
    classes, acumulado = {}, 0.0
    for chave, valor in itens:
        participacao_antes = acumulado / total
        classes[chave] = "A" if participacao_antes < corte_a else ("B" if participacao_antes < corte_b else "C")
        acumulado += valor
    return classes
