"""Padronização de nomes de colunas (snake_case, sem acento), igual à regra da bronze do Desafio 2."""
from __future__ import annotations

import re
import unicodedata

_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_NAO_ALFANUM = re.compile(r"[^0-9a-zA-Z_]+")


def normalizar_nome_coluna(nome: str) -> str:
    """'DataEntregaPrevista' -> 'data_entrega_prevista'; 'Preço Unitário' -> 'preco_unitario'.

    Colunas de linhagem que começam com '_' mantêm o prefixo ('_run_id' continua '_run_id').
    """
    if not nome or not nome.strip():
        raise ValueError("nome de coluna vazio")
    prefixo = "_" if nome.startswith("_") else ""
    sem_acento = unicodedata.normalize("NFKD", nome.strip()).encode("ascii", "ignore").decode("ascii")
    partes = _CAMEL.sub("_", sem_acento)
    limpo = _NAO_ALFANUM.sub("_", partes).strip("_").lower()
    limpo = re.sub(r"_+", "_", limpo)
    if not limpo:
        raise ValueError(f"nome de coluna sem caracteres válidos: {nome!r}")
    return prefixo + limpo


def normalizar_colunas(nomes: list[str]) -> list[str]:
    """Normaliza uma lista e falha se duas colunas colidirem no mesmo nome."""
    saida = [normalizar_nome_coluna(n) for n in nomes]
    repetidas = sorted({n for n in saida if saida.count(n) > 1})
    if repetidas:
        raise ValueError(f"colunas duplicadas após normalizar: {repetidas}")
    return saida
