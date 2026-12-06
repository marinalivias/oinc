from datetime import date

from oinc.modelos import Conta, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.cartao import comprometido, datas_fatura, divida, fatura, fatura_do_dia, pagar
from oinc.servicos.saldo import resumo_mes


def preparar(con):
    contas = RepositorioContas(con)
    banco = contas.salvar(Conta("Banco", saldo_inicial=500000))
    cartao = contas.salvar(Conta("Cartão", "cartao", dia_fechamento=3, dia_vencimento=10, limite=200000))
    mercado = next(c.id for c in RepositorioCategorias(con).listar() if c.nome == "Mercado")
    return banco, cartao, mercado


def test_datas_da_fatura():
    cartao = Conta("C", "cartao", dia_fechamento=3, dia_vencimento=10)
    assert datas_fatura(cartao, 2026, 12) == (date(2026, 11, 3), date(2026, 12, 3), date(2026, 12, 10))
    virada = Conta("V", "cartao", dia_fechamento=28, dia_vencimento=5)
    assert datas_fatura(virada, 2026, 12) == (date(2026, 10, 28), date(2026, 11, 28), date(2026, 12, 5))
    assert fatura_do_dia(cartao, date(2026, 12, 2)) == (2026, 12)
    assert fatura_do_dia(cartao, date(2026, 12, 3)) == (2027, 1)


def test_fatura_compras_parcelas_e_pagamento(con):
    banco, cartao, mercado = preparar(con)
    repo = RepositorioMovimentacoes(con)
    repo.salvar(Movimentacao("despesa", 10000, "2026-11-20", cartao.id, "Mercado", mercado, metodo="credito"))
    estorno = next(c.id for c in RepositorioCategorias(con).listar() if c.nome == "Estornos")
    repo.salvar(Movimentacao("receita", 2000, "2026-11-21", cartao.id, "Estorno", estorno))
    repo.salvar(Movimentacao("despesa", 2000, "2026-11-21", cartao.id, "Compra", mercado))
    repo.salvar_parcelado(Movimentacao("despesa", 30000, "2026-11-25", cartao.id, "Tênis", mercado, metodo="credito"), 3)
    f = fatura(con, cartao, 2026, 12)
    assert f.total == 20000
    assert f.situacao(date(2026, 12, 1)) == "Aberta"
    assert f.situacao(date(2026, 12, 5)) == "Fechada"
    assert f.situacao(date(2026, 12, 11)) == "Atrasada"
    assert fatura(con, cartao, 2027, 1).total == 10000
    assert divida(con, cartao, date(2026, 12, 31)) == 30000
    assert comprometido(con, cartao) == 40000
    pagar(con, f, banco.id, f.total, "2026-12-08")
    assert fatura(con, cartao, 2026, 12).situacao(date(2026, 12, 11)) == "Paga"
    assert resumo_mes(con, 2026, 12).despesas == 10000


def test_saldo_conta_so_dinheiro(con):
    from oinc.servicos.saldo import evolucao_saldo, saldo_total

    banco, cartao, mercado = preparar(con)
    repo = RepositorioMovimentacoes(con)
    repo.salvar(Movimentacao("despesa", 10000, "2026-11-20", cartao.id, "Mercado", mercado, metodo="credito"))
    assert saldo_total(con, ate="2026-12-01") == 500000
    pagar(con, fatura(con, cartao, 2026, 12), banco.id, 10000, "2026-12-09")
    assert saldo_total(con, ate="2026-12-31") == 490000
    pontos = dict(evolucao_saldo(con, 2026, 12, 10))
    assert pontos[8] == 500000 and pontos[9] == 490000


def test_pagamento_sem_fatura_vira_gasto(con):
    from oinc.servicos.cartao import ajustar_pagamentos_sem_fatura

    banco, cartao, mercado = preparar(con)
    repo = RepositorioMovimentacoes(con)
    repo.salvar(Movimentacao("despesa", 10000, "2026-11-20", cartao.id, "Mercado", mercado))
    pagar(con, fatura(con, cartao, 2026, 12), banco.id, 10000, "2026-12-08")
    pagar(con, fatura(con, cartao, 2026, 9), banco.id, 5000, "2026-09-08")
    assert ajustar_pagamentos_sem_fatura(con, cartao) == 1
    assert resumo_mes(con, 2026, 9).despesas == 5000
    assert fatura(con, cartao, 2026, 12).situacao(date(2026, 12, 20)) == "Paga"


def test_marcar_e_desmarcar_fatura_paga(con):
    from oinc.servicos.cartao import desmarcar_paga, marcar_paga

    banco, cartao, mercado = preparar(con)
    RepositorioMovimentacoes(con).salvar(Movimentacao("despesa", 10000, "2026-11-20", cartao.id, "Mercado", mercado))
    f = fatura(con, cartao, 2026, 12)
    assert marcar_paga(con, f, banco.id, "2026-12-05") == 10000
    f = fatura(con, cartao, 2026, 12)
    assert f.situacao(date(2026, 12, 6)) == "Paga"
    assert marcar_paga(con, f, banco.id) == 0
    desmarcar_paga(con, f)
    assert fatura(con, cartao, 2026, 12).pago == 0
