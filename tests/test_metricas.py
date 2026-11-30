import math

import pytest

from almox_utils import classificar_abc, cobertura_dias, consumo_medio_diario, desvio_lead_time, status_cobertura


def test_consumo_medio_diario():
    assert consumo_medio_diario(900, 90) == 10


def test_consumo_negativo_vira_zero():
    assert consumo_medio_diario(-5, 10) == 0


def test_janela_invalida():
    with pytest.raises(ValueError):
        consumo_medio_diario(10, 0)


def test_cobertura_sem_consumo_e_infinita():
    assert math.isinf(cobertura_dias(100, 0))


def test_cobertura_normal():
    assert cobertura_dias(300, 10) == 30


@pytest.mark.parametrize(
    ("cobertura", "lead", "esperado"),
    [
        (5, 10, "RISCO DE RUPTURA"),
        (11, 10, "JUSTO"),
        (30, 10, "OK"),
        (math.inf, 10, "SEM CONSUMO"),
    ],
)
def test_status_cobertura(cobertura, lead, esperado):
    assert status_cobertura(cobertura, lead) == esperado


def test_desvio_lead_time():
    assert desvio_lead_time(17, 12) == 5
    assert desvio_lead_time(10, 12) == -2


def test_abc_classico_80_15_5():
    valores = {"m1": 800, "m2": 100, "m3": 50, "m4": 30, "m5": 20}
    assert classificar_abc(valores) == {"m1": "A", "m2": "B", "m3": "B", "m4": "C", "m5": "C"}


def test_abc_item_que_cruza_o_corte_ainda_e_a():
    # m1 tem 70%: o acumulado antes de m2 é 70% < 80%, então m2 (que leva a 90%) também é A
    assert classificar_abc({"m1": 70, "m2": 20, "m3": 10})["m2"] == "A"


def test_abc_empate_deterministico():
    r1 = classificar_abc({"b": 10, "a": 10, "c": 1})
    r2 = classificar_abc({"a": 10, "c": 1, "b": 10})
    assert r1 == r2


def test_abc_tudo_zero_vira_c():
    assert set(classificar_abc({"m1": 0, "m2": 0}).values()) == {"C"}


def test_abc_cortes_invalidos():
    with pytest.raises(ValueError):
        classificar_abc({"m1": 1}, corte_a=0.9, corte_b=0.8)
