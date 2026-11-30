"""Regras de qualidade declarativas: a mesma lista vira expressão SQL no Spark e teste no pytest.

Cada regra é uma expressão SQL que deve ser VERDADEIRA para a linha estar boa. No notebook 03_silver,
`F.expr(regra.expressao)` marca as linhas; aqui, `avaliar_regras` aplica a versão Python (`checar`) a
dicionários, para o CI provar que a regra faz o que diz sem precisar de cluster.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RegraQualidade:
    tabela: str
    nome: str
    expressao: str                       # SQL usado no Spark
    checar: Callable[[dict], bool]       # equivalente em Python, usado nos testes
    bloqueante: bool = True              # True: a linha vai para a quarentena; False: só conta


def _num(v) -> float | None:
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def _data(v) -> datetime | None:
    if isinstance(v, datetime):
        return v
    try:
        return datetime.fromisoformat(str(v))
    except (TypeError, ValueError):
        return None


REGRAS_PADRAO: list[RegraQualidade] = [
    RegraQualidade("materiais", "classe_abc_valida", "classe_abc IN ('A','B','C')",
                   lambda r: r.get("classe_abc") in ("A", "B", "C")),
    RegraQualidade("materiais", "ponto_pedido_maior_que_seguranca", "ponto_pedido >= estoque_seguranca",
                   lambda r: (_num(r.get("ponto_pedido")) or 0) >= (_num(r.get("estoque_seguranca")) or 0),
                   bloqueante=False),
    RegraQualidade("fornecedores", "lead_time_positivo", "lead_time_medio_dias > 0",
                   lambda r: (_num(r.get("lead_time_medio_dias")) or 0) > 0),
    RegraQualidade("pedidos_compra", "quantidade_positiva", "quantidade > 0",
                   lambda r: (_num(r.get("quantidade")) or 0) > 0),
    RegraQualidade("pedidos_compra", "preco_positivo", "preco_unitario > 0",
                   lambda r: (_num(r.get("preco_unitario")) or 0) > 0),
    RegraQualidade("pedidos_compra", "entrega_depois_da_emissao", "data_entrega_prevista >= data_emissao",
                   lambda r: (_data(r.get("data_entrega_prevista")) or datetime.min)
                   >= (_data(r.get("data_emissao")) or datetime.max)),
    RegraQualidade("movimentos_estoque", "tipo_valido", "tipo_movimento IN ('ENTRADA','SAIDA','AJUSTE')",
                   lambda r: r.get("tipo_movimento") in ("ENTRADA", "SAIDA", "AJUSTE")),
    RegraQualidade("movimentos_estoque", "quantidade_nao_nula", "quantidade IS NOT NULL AND quantidade <> 0",
                   lambda r: (_num(r.get("quantidade")) or 0) != 0),
]


def regras_da_tabela(tabela: str, regras: list[RegraQualidade] | None = None) -> list[RegraQualidade]:
    return [r for r in (regras or REGRAS_PADRAO) if r.tabela == tabela]


def avaliar_regras(tabela: str, linhas: list[dict], regras: list[RegraQualidade] | None = None) -> dict[str, int]:
    """Conta violações por regra. Mesmo resultado que o notebook obtém com F.expr no Spark."""
    contagem = {}
    for regra in regras_da_tabela(tabela, regras):
        contagem[regra.nome] = sum(0 if regra.checar(linha) else 1 for linha in linhas)
    return contagem
