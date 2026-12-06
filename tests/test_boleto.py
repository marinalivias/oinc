from datetime import date

from oinc.importacao.boleto import BASE_NOVA, ler_boleto, vencimento_por_fator

HOJE = date(2026, 12, 6)


def linha_banco(vencimento: date, centavos: int) -> str:
    fator = 1000 + (vencimento - BASE_NOVA).days
    return f"00190.00009 01234.567890 12345.678901 2 {fator:04d}{centavos:010d}"


def linha_convenio(centavos: int) -> str:
    codigo = f"8260{centavos:011d}" + "1" * 29
    blocos = [codigo[i:i + 11] for i in range(0, 44, 11)]
    return " ".join(f"{b}-0" for b in blocos)


def test_boleto_bancario():
    texto = f"""
    Beneficiário: Escola Inventada de Teste Ltda    CNPJ 00.000.000/0001-00
    Vencimento                      20/12/2026
    {linha_banco(date(2026, 12, 20), 42150)}
    """
    boleto = ler_boleto(texto, HOJE)
    assert boleto.valor == 42150
    assert boleto.vencimento == date(2026, 12, 20)
    assert boleto.beneficiario == "Escola Inventada de Teste Ltda"


def test_fator_escolhe_a_data_mais_proxima():
    assert vencimento_por_fator(1000, HOJE) == BASE_NOVA
    assert vencimento_por_fator(9000, date(2020, 1, 1)) == date(2022, 5, 29)
    assert vencimento_por_fator(0, HOJE) is None


def test_boleto_sem_valor_na_linha_usa_o_texto():
    texto = f"""
    Cedente  Clube Fictício
    Data de vencimento: 15/01/2027
    (=) Valor do documento   1.234,56
    {linha_banco(date(2027, 1, 15), 0)}
    """
    boleto = ler_boleto(texto, HOJE)
    assert boleto.valor == 123456
    assert boleto.beneficiario == "Clube Fictício"


def test_conta_de_consumo():
    texto = f"""
    Vencimento 10/01/2027
    {linha_convenio(8990)}
    """
    boleto = ler_boleto(texto, HOJE)
    assert boleto.valor == 8990
    assert boleto.vencimento == date(2027, 1, 10)


def test_texto_sem_boleto():
    assert ler_boleto("só um texto qualquer 123", HOJE) is None
