from datetime import date

from oinc.importacao.importador import Importador, limpar
from oinc.importacao.leitores import Transacao, identificar, ler_mercadopago, ler_nubank
from oinc.modelos import Conta, ContaFixa, Movimentacao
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


FATURA = """
Olá, Fulana.
Data de vencimento: 09 FEV 2026
Período vigente: 02 JAN a 02 FEV
Limite total do cartão de crédito: R$ 2.000,00
TRANSAÇÕES             DE 02 JAN A 02 FEV
                   Fulana de Tal                                                                     R$ 344,00
                    28 DEZ         •••• 1234    Loja Teste - Parcela 2/3                                 R$ 100,00
                    10 JAN         •••• 1234    Mp *Cafeteria Boa                                         R$ 30,00
                    11 JAN             Estorno de "Mp *Cafeteria Boa"                                    −R$ 30,00
                    15 JAN         •••• 1234    Servico Online                                            R$ 240,00
                    15 JAN             IOF de "Servico Online"                                            R$ 4,00
                   Pagamentos                                                                        -R$ 50,00
                    05 JAN             Pagamento em 05 JAN                                               −R$ 50,00
"""


def test_le_fatura_nubank():
    from oinc.importacao.leitores import info_fatura, ler_fatura_nubank

    assert identificar(FATURA) == "nubank_cartao"
    info = info_fatura(FATURA)
    assert (info.dia_fechamento, info.dia_vencimento, info.limite) == (2, 9, 200000)
    transacoes = ler_fatura_nubank(FATURA)
    assert [(t.data, t.descricao, t.valor, t.detalhe) for t in transacoes] == [
        (date(2025, 12, 28), "Loja Teste", -10000, "2/3"),
        (date(2026, 1, 10), "Mp *Cafeteria Boa", -3000, ""),
        (date(2026, 1, 11), 'Estorno de "Mp *Cafeteria Boa"', 3000, ""),
        (date(2026, 1, 15), "Servico Online", -24000, ""),
        (date(2026, 1, 15), 'IOF de "Servico Online"', -400, ""),
    ]
    assert transacoes[0].origem_id == "nucc|loja teste|3|2026-01|2"


def test_importa_fatura_com_parcela_futura(con):
    from oinc.importacao.leitores import ler_fatura_nubank
    from oinc.servicos.cartao import fatura

    cartao = RepositorioContas(con).salvar(Conta("Cartão", "cartao", dia_fechamento=2, dia_vencimento=9))
    importador = Importador(con, {"nubank_cartao": cartao.id})
    itens = importador.preparar(ler_fatura_nubank(FATURA))
    assert sum(1 for i in itens if i.prevista) == 1
    importador.aplicar(itens)
    movs = RepositorioMovimentacoes(con).listar()
    assert {m.descricao for m in movs} >= {"Loja Teste", "Cafeteria Boa", "Estorno de Cafeteria Boa", "IOF de Servico Online"}
    assert fatura(con, cartao, 2026, 2).total == 34400
    assert fatura(con, cartao, 2026, 3).total == 10000
    iof = next(m for m in movs if m.descricao == "IOF de Servico Online")
    servico = next(m for m in movs if m.descricao == "Servico Online")
    assert iof.categoria_id == servico.categoria_id
    novamente = importador.preparar(ler_fatura_nubank(FATURA))
    assert {i.acao for i in novamente} <= {"duplicado", "atualizar"}


def test_le_nubank_csv():
    from oinc.importacao.leitores import ler_nubank_csv

    texto = (
        "Data,Valor,Identificador,Descrição\n"
        "01/03/2026,-22.90,aaa-1,Compra no débito - Servico de Video\n"
        "02/03/2026,72.00,aaa-2,Transferência Recebida - Fulano de Tal - •••.000.000-•• - BANCO (0001) Agência: 1\n"
    )
    transacoes = ler_nubank_csv(texto)
    assert [(t.data.day, t.descricao, t.detalhe, t.valor, t.origem_id) for t in transacoes] == [
        (1, "Compra no débito", "Servico de Video", -2290, "nucsv|aaa-1"),
        (2, "Transferência Recebida", "Fulano de Tal", 7200, "nucsv|aaa-2"),
    ]


def test_lancamento_manual_nao_entra_de_novo(con):
    importador, transacoes, nu, _ = preparar(con)
    mercado = next(c for c in RepositorioCategorias(con).listar() if c.nome == "Mercado")
    manual = RepositorioMovimentacoes(con).salvar(
        Movimentacao(tipo="despesa", valor=1290, data="2026-03-04", conta_id=nu.id, descricao="spotify", categoria_id=mercado.id)
    )
    itens = importador.preparar(transacoes)
    registrado = [i for i in itens if i.acao == "registrado"]
    assert [i.registrado_id for i in registrado] == [manual.id]
    importador.aplicar(itens)
    spotify = [m for m in RepositorioMovimentacoes(con).listar() if m.valor == 1290]
    assert len(spotify) == 1
    assert spotify[0].origem_id
    novo = Importador(con, importador.contas).preparar(transacoes)
    assert not [i for i in novo if i.acao in ("despesa", "receita", "transferencia", "cofrinho", "registrado")]


def test_transferencia_entre_contas_importada_em_partes(con):
    contas = RepositorioContas(con)
    banco_a = contas.salvar(Conta("Banco A"))
    banco_b = contas.salvar(Conta("Banco B"))
    entrada = Transacao("nubank", date(2026, 3, 7), "Transferência recebida pelo Pix", 50000, "a|1", "Fulana de Tal - 000")
    saida = Transacao("mercadopago", date(2026, 3, 7), "Transferência Pix enviada", -50000, "b|1", "Fulana de Tal")
    primeiro = Importador(con, {"nubank": banco_a.id})
    primeiro.aplicar(primeiro.preparar([entrada]))
    nome = RepositorioMovimentacoes(con).listar()[0].descricao
    assert limpar(saida) == nome
    segundo = Importador(con, {"mercadopago": banco_b.id})
    itens = segundo.preparar([saida])
    assert [i.acao for i in itens] == ["converter"]
    contagem = segundo.aplicar(itens)
    assert contagem["transferencias"] == 1
    movs = RepositorioMovimentacoes(con).listar()
    assert len(movs) == 1
    assert (movs[0].tipo, movs[0].conta_id, movs[0].conta_destino_id) == ("transferencia", banco_b.id, banco_a.id)
