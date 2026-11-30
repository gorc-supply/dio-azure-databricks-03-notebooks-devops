import pytest

from almox_utils import normalizar_colunas, normalizar_nome_coluna


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("DataEntregaPrevista", "data_entrega_prevista"),
        ("IdMaterial", "id_material"),
        ("ClasseABC", "classe_abc"),
        ("UF", "uf"),
        ("Preço Unitário", "preco_unitario"),
        ("  lead time (dias) ", "lead_time_dias"),
        ("_run_id", "_run_id"),
        ("já_snake_case", "ja_snake_case"),
    ],
)
def test_normaliza_nomes(entrada, esperado):
    assert normalizar_nome_coluna(entrada) == esperado


def test_nome_vazio_falha():
    with pytest.raises(ValueError):
        normalizar_nome_coluna("   ")


def test_colisao_de_nomes_falha():
    with pytest.raises(ValueError, match="duplicadas"):
        normalizar_colunas(["IdMaterial", "id_material"])


def test_lista_sem_colisao():
    assert normalizar_colunas(["IdMaterial", "Descricao"]) == ["id_material", "descricao"]
