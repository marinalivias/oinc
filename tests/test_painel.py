from datetime import date

from oinc.modelos import Conta, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.painel import dicas, humor, pode_gastar_por_dia
from oinc.servicos.saldo import evolucao_saldo, gastos_por_dia


def lancar(con, tipo, valor, data, categoria):
    conta = RepositorioContas(con).listar()[0]
    cat = next(c.id for c in RepositorioCategorias(con).listar() if c.nome == categoria)
    RepositorioMovimentacoes(con).salvar(Movimentacao(tipo, valor, data, conta.id, categoria_id=cat))


def test_humor_sem_lancamentos(con):
    assert humor(con, 2026, 12).mascote == "mascote_dormindo.svg"


def test_humor_feliz_e_preocupado(con):
    lancar(con, "receita", 100000, "2026-12-01", "Salário")
    lancar(con, "despesa", 30000, "2026-12-02", "Mercado")
    h = humor(con, 2026, 12)
    assert h.mascote == "mascote_feliz.svg" and "R$ 700,00" in h.texto
    lancar(con, "despesa", 90000, "2026-12-03", "Aluguel")
    h = humor(con, 2026, 12)
    assert h.mascote == "mascote_preocupado.svg" and "R$ 200,00" in h.texto


def test_pode_gastar_por_dia(con):
    lancar(con, "receita", 100000, "2026-12-01", "Salário")
    lancar(con, "despesa", 10000, "2026-12-02", "Mercado")
    assert pode_gastar_por_dia(con, 2026, 12, date(2026, 12, 23)) == 90000 // 9
    assert pode_gastar_por_dia(con, 2026, 11, date(2026, 12, 23)) is None


def test_pode_gastar_nunca_negativo(con):
    lancar(con, "despesa", 10000, "2026-12-02", "Mercado")
    assert pode_gastar_por_dia(con, 2026, 12, date(2026, 12, 2)) == 0


def test_evolucao_e_gastos_por_dia(con):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco", saldo_inicial=50000))
    repo = RepositorioMovimentacoes(con)
    salario = next(c.id for c in RepositorioCategorias(con).listar() if c.nome == "Salário")
    mercado = next(c.id for c in RepositorioCategorias(con).listar() if c.nome == "Mercado")
    repo.salvar(Movimentacao("receita", 20000, "2026-11-30", conta.id, categoria_id=salario))
    repo.salvar(Movimentacao("despesa", 5000, "2026-12-02", conta.id, categoria_id=mercado))
    repo.salvar(Movimentacao("despesa", 1000, "2026-12-02", conta.id, categoria_id=mercado))
    repo.salvar(Movimentacao("receita", 3000, "2026-12-04", conta.id, categoria_id=salario))
    assert evolucao_saldo(con, 2026, 12, 4) == [(0, 70000), (1, 70000), (2, 64000), (3, 64000), (4, 67000)]
    assert gastos_por_dia(con, 2026, 12) == {2: 6000}


def test_dicas_comparam_com_mes_anterior(con):
    lancar(con, "despesa", 10000, "2026-11-10", "Delivery")
    lancar(con, "despesa", 50000, "2026-11-10", "Roupas")
    lancar(con, "despesa", 15000, "2026-12-10", "Delivery")
    lancar(con, "despesa", 10000, "2026-12-10", "Roupas")
    textos = [d.texto for d in dicas(con, 2026, 12)]
    assert textos == [
        "Alimentação subiu 50% em relação a novembro",
        "Você gastou 80% menos com Compras que em novembro",
    ]


def test_melhor_mes_do_ano(con):
    lancar(con, "receita", 10000, "2026-11-01", "Salário")
    lancar(con, "receita", 50000, "2026-12-01", "Salário")
    assert any(d.texto == "Melhor mês do ano até agora" for d in dicas(con, 2026, 12))


def test_dica_com_aumento_grande_nao_mostra_porcentagem(con):
    lancar(con, "despesa", 2500, "2026-11-10", "Aluguel")
    lancar(con, "despesa", 42200, "2026-12-10", "Aluguel")
    lancar(con, "despesa", 50000, "2026-11-10", "Outros gastos")
    textos = [d.texto for d in dicas(con, 2026, 12)]
    assert textos[0] == "Moradia foi de R$ 25,00 em novembro para R$ 422,00 agora"
    assert all("Outros gastos" not in t for t in textos)
    assert dicas(con, 2026, 12)[0].destaque == "Moradia"
