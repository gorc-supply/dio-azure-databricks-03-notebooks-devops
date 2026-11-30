from almox_utils import REGRAS_PADRAO, avaliar_regras


def test_toda_regra_tem_expressao_sql():
    for regra in REGRAS_PADRAO:
        assert regra.expressao.strip(), regra.nome


def test_nomes_de_regra_unicos_por_tabela():
    vistos = set()
    for regra in REGRAS_PADRAO:
        chave = (regra.tabela, regra.nome)
        assert chave not in vistos
        vistos.add(chave)


def test_pedido_com_entrega_antes_da_emissao_e_pego():
    linhas = [
        {"quantidade": 10, "preco_unitario": 2.5, "data_emissao": "2026-11-01 00:00:00",
         "data_entrega_prevista": "2026-11-10 00:00:00"},
        {"quantidade": 10, "preco_unitario": 2.5, "data_emissao": "2026-11-10 00:00:00",
         "data_entrega_prevista": "2026-11-01 00:00:00"},
        {"quantidade": 0, "preco_unitario": -1, "data_emissao": "2026-11-01 00:00:00",
         "data_entrega_prevista": "2026-11-02 00:00:00"},
    ]
    assert avaliar_regras("pedidos_compra", linhas) == {
        "quantidade_positiva": 1,
        "preco_positivo": 1,
        "entrega_depois_da_emissao": 1,
    }


def test_movimento_com_tipo_invalido():
    linhas = [{"tipo_movimento": "SAIDA", "quantidade": 3}, {"tipo_movimento": "ESTORNO", "quantidade": 3}]
    assert avaliar_regras("movimentos_estoque", linhas)["tipo_valido"] == 1


def test_data_invalida_conta_como_violacao():
    linhas = [{"quantidade": 1, "preco_unitario": 1, "data_emissao": "ontem", "data_entrega_prevista": "hoje"}]
    assert avaliar_regras("pedidos_compra", linhas)["entrega_depois_da_emissao"] == 1
