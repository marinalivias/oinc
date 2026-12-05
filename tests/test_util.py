from datetime import date

import pytest

from financas.util import formatar, para_centavos, para_data, somar_meses


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("10", 1000),
        ("10,5", 1050),
        ("10,50", 1050),
        ("1.234,56", 123456),
        ("1234.56", 123456),
        ("1.234", 123400),
        ("R$ 99,90", 9990),
        ("0,01", 1),
    ],
)
def test_para_centavos(texto, esperado):
    assert para_centavos(texto) == esperado


@pytest.mark.parametrize("texto", ["", "abc", "1,234", "R$"])
def test_para_centavos_invalido(texto):
    with pytest.raises(ValueError):
        para_centavos(texto)


def test_formatar():
    assert formatar(123456) == "R$ 1.234,56"
    assert formatar(-500) == "-R$ 5,00"
    assert formatar(7, sinal=True) == "+R$ 0,07"


def test_para_data():
    assert para_data("05/12/2026") == date(2026, 12, 5)
    assert para_data("2026-12-05") == date(2026, 12, 5)
    with pytest.raises(ValueError):
        para_data("32/01/2026")


def test_somar_meses():
    assert somar_meses(2026, 12, 1) == (2027, 1)
    assert somar_meses(2026, 1, -1) == (2025, 12)
    assert somar_meses(2026, 5, 0) == (2026, 5)
