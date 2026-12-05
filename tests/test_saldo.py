from financas.modelos import Conta, Movimentacao
from financas.repositorios.categorias import RepositorioCategorias
from financas.repositorios.contas import RepositorioContas
from financas.repositorios.movimentacoes import RepositorioMovimentacoes
from financas.servicos.saldo import gastos_por_categoria, resumo_mes, saldo_total, saldos_por_conta


def id_categoria(con, nome):
    return next(c.id for c in RepositorioCategorias(con).listar() if c.nome == nome)


def preparar(con):
    contas = RepositorioContas(con)
    banco = contas.salvar(Conta(nome="Banco", saldo_inicial=100000))
    carteira = contas.listar()[0] if contas.listar()[0].nome == "Carteira" else contas.listar()[1]
    movs = RepositorioMovimentacoes(con)
    movs.salvar(Movimentacao("receita", 500000, "2026-12-05", banco.id, categoria_id=id_categoria(con, "Salario")))
    movs.salvar(Movimentacao("despesa", 30000, "2026-12-06", banco.id, categoria_id=id_categoria(con, "Mercado")))
    movs.salvar(Movimentacao("despesa", 5000, "2026-12-07", banco.id, categoria_id=id_categoria(con, "Delivery")))
    movs.salvar(Movimentacao("despesa", 150000, "2026-12-10", banco.id, categoria_id=id_categoria(con, "Aluguel")))
    movs.salvar(Movimentacao("transferencia", 20000, "2026-12-08", banco.id, conta_destino_id=carteira.id))
    movs.salvar(Movimentacao("despesa", 2000, "2026-11-20", carteira.id, categoria_id=id_categoria(con, "Farmacia")))
    return banco, carteira


def test_saldos_por_conta(con):
    banco, carteira = preparar(con)
    saldos = saldos_por_conta(con)
    assert saldos[banco.id] == 100000 + 500000 - 30000 - 5000 - 150000 - 20000
    assert saldos[carteira.id] == 20000 - 2000


def test_transferencia_nao_muda_saldo_total(con):
    preparar(con)
    assert saldo_total(con) == 100000 + 500000 - 30000 - 5000 - 150000 - 2000


def test_saldo_ate_data(con):
    banco, carteira = preparar(con)
    saldos = saldos_por_conta(con, ate="2026-12-01")
    assert saldos[banco.id] == 100000
    assert saldos[carteira.id] == -2000


def test_resumo_mes_ignora_transferencia(con):
    preparar(con)
    resumo = resumo_mes(con, 2026, 12)
    assert resumo.receitas == 500000
    assert resumo.despesas == 185000
    assert resumo.resultado == 315000


def test_gastos_agrupados_pela_categoria_pai(con):
    preparar(con)
    gastos = {g.nome: g.total for g in gastos_por_categoria(con, 2026, 12)}
    assert gastos == {"Moradia": 150000, "Alimentacao": 35000}


def test_excluida_nao_conta(con):
    preparar(con)
    repo = RepositorioMovimentacoes(con)
    aluguel = next(m for m in repo.listar() if m.valor == 150000)
    repo.excluir(aluguel.id)
    assert resumo_mes(con, 2026, 12).despesas == 35000
