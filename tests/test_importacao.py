from datetime import date

from oinc.importacao.importador import Importador, limpar
from oinc.importacao.leitores import Transacao, identificar, ler_mercadopago, ler_nubank
from oinc.modelos import Conta, ContaFixa
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.cofrinhos import RepositorioCofrinhos
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes

NUBANK = """
                                                                                                    Fulana de Tal
01 DE MARÇO DE 2026 a 31 DE MARÇO DE 2026                                                VALORES EM R$
Movimentações

02 MAR 2026       Total de entradas                                                                + 1.500,00

                  Transferência recebida pelo Pix           EMPRESA EXEMPLO LTDA - 00.000.000/0001-00 -            1.500,00

                                                            BANCO X (0001) Agência: 1 Conta: 1

03 MAR 2026       Total de saídas                                                                   - 412,90

                  Transferência enviada pelo Pix            Fulana de Tal - •••.000.000-•• -                         400,00

                                                            OUTRO BANCO (0002) Agência: 1

                  Compra no débito                          DL*Spotify P123                                            12,90
"""

MERCADOPAGO = """
                                                                                     EXTRATO DE CONTA
                                           Entradas: R$ 400,00
                                           DETALHE DOS MOVIMENTOS

Data           Descrição                        ID da operação                  Valor                   Saldo



               Pix recebido Fulana de
03-03-2026                                      111111111111                R$ 400,00               R$ 400,00
               Tal


03-03-2026     Dinheiro reservado Viagem        222222222222                R$ -100,00              R$ 300,00



04-03-2026     Pagamento iFood                  333333333333                R$ -45,50               R$ 254,50



04-03-2026     Rendimentos                      444444444444                R$ 0,03                 R$ 254,53



05-03-2026     Rendimentos                      555555555555                R$ 0,02                 R$ 254,55


               Pagamento com Pix
05-03-2026     LOJA QUALQUER DE                 666666666666                R$ -80,00               R$ 174,55
               COISAS LTDA
"""


def test_le_nubank():
    assert identificar(NUBANK) == "nubank"
    transacoes = ler_nubank(NUBANK)
    assert [(t.data.day, t.descricao, t.valor) for t in transacoes] == [
        (2, "Transferência recebida pelo Pix", 150000),
        (3, "Transferência enviada pelo Pix", -40000),
        (3, "Compra no débito", -1290),
    ]
    assert transacoes[0].detalhe == "EMPRESA EXEMPLO LTDA"


def test_le_mercadopago():
    assert identificar(MERCADOPAGO) == "mercadopago"
    transacoes = ler_mercadopago(MERCADOPAGO)
    assert [(t.descricao, t.valor) for t in transacoes] == [
        ("Pix recebido Fulana de Tal", 40000),
        ("Dinheiro reservado Viagem", -10000),
        ("Pagamento iFood", -4550),
        ("Rendimentos", 3),
        ("Rendimentos", 2),
        ("Pagamento com Pix LOJA QUALQUER DE COISAS LTDA", -8000),
    ]
    assert transacoes[0].origem_id == "mp|111111111111"


def test_limpar_descricao():
    t = Transacao("mercadopago", date(2026, 3, 5), "Pagamento com Pix LOJA QUALQUER DE COISAS LTDA", -8000, "x")
    assert limpar(t) == "Loja Qualquer de Coisas"
    assert limpar(Transacao("nubank", date(2026, 3, 3), "Compra no débito", -1290, "y", "DL*Spotify P123")) == "Spotify P123"


def preparar(con):
    contas = RepositorioContas(con)
    nu = contas.salvar(Conta("Nubank"))
    mp = contas.salvar(Conta("Mercado Pago"))
    transacoes = ler_nubank(NUBANK) + ler_mercadopago(MERCADOPAGO)
    return Importador(con, {"nubank": nu.id, "mercadopago": mp.id}), transacoes, nu, mp


def test_importa_com_transferencia_cofrinho_e_rendimentos(con):
    importador, transacoes, nu, mp = preparar(con)
    spotify = RepositorioContasFixas(con).salvar(
        ContaFixa("Spotify", 1290, 15, next(c.id for c in RepositorioCategorias(con).listar() if c.nome == "Assinaturas"), nu.id)
    )
    itens = importador.preparar(transacoes)
    acoes = {(i.acao, i.descricao) for i in itens}
    assert ("transferencia", "Transferência entre contas") in acoes
    assert ("cofrinho", "Viagem") in acoes
    assert ("receita", "Rendimentos de março") in acoes
    revisar = [i.descricao for i in itens if i.revisar]
    assert revisar == ["Empresa Exemplo", "Loja Qualquer de Coisas"]
    contagem = importador.aplicar(itens)
    assert contagem == {"lancamentos": 5, "transferencias": 1, "cofrinhos": 1, "ignorados": 0}
    movs = RepositorioMovimentacoes(con).listar()
    pago = next(m for m in movs if m.fixa_id)
    assert pago.fixa_id == spotify.id and pago.descricao == "Spotify"
    delivery = next(m for m in movs if m.descricao == "iFood")
    assert RepositorioCategorias(con).obter(delivery.categoria_id).nome == "Delivery"
    viagem = RepositorioCofrinhos(con).listar()[0]
    assert RepositorioCofrinhos(con).guardado(viagem.id) == 10000


def test_reimportar_nao_duplica(con):
    importador, transacoes, _, _ = preparar(con)
    importador.aplicar(importador.preparar(transacoes))
    total = len(RepositorioMovimentacoes(con).listar())
    itens = importador.preparar(transacoes)
    assert all(i.acao in ("duplicado", "par") for i in itens)
    importador.aplicar(itens)
    assert len(RepositorioMovimentacoes(con).listar()) == total


def test_liga_fixa_pelo_valor_exato(con):
    importador, transacoes, nu, mp = preparar(con)
    compras = next(c.id for c in RepositorioCategorias(con).listar() if c.nome == "Eletrônicos")
    fixa = RepositorioContasFixas(con).salvar(ContaFixa("Parcela", 8000, 15, compras, mp.id))
    itens = importador.preparar(transacoes)
    loja = next(i for i in itens if i.transacao.valor == -8000)
    assert loja.fixa_id == fixa.id and loja.categoria_id == compras and not loja.revisar
