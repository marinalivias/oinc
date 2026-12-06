from datetime import date

import pytest

from oinc.erros import ErroValidacao
from oinc.modelos import Cofrinho, Conta, ContaFixa, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.cofrinhos import RepositorioCofrinhos
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.anual import historico, medias, meses_do_ano, por_metodo_mes
from oinc.servicos.previsao import Ajuste, base_mensal, projetar
from oinc.servicos.rapido import interpretar
from oinc.servicos.saldo import resumo_mes, saldo_total


def cat(con, nome):
    return next(c.id for c in RepositorioCategorias(con).listar() if c.nome == nome)


def conta(con):
    return RepositorioContas(con).listar()[0].id


@pytest.mark.parametrize(
    "texto, valor, descricao, tipo, metodo, parcelas",
    [
        ("4 vendinha", 400, "Vendinha", None, None, 1),
        ("vendinha 4", 400, "Vendinha", None, None, 1),
        ("4,50 pão na padaria pix", 450, "Pão na padaria", None, "pix", 1),
        ("600 notebook 6x", 60000, "Notebook", None, "credito", 6),
        ("+1500 salário", 150000, "Salário", "receita", None, 1),
        ("recebi 50 do joão", 5000, "João", "receita", None, 1),
        ("R$ 12 açaí débito", 1200, "Açaí", None, "debito", 1),
    ],
)
def test_interpretar(texto, valor, descricao, tipo, metodo, parcelas):
    r = interpretar(texto)
    assert (r.valor, r.descricao, r.tipo, r.metodo, r.parcelas) == (valor, descricao, tipo, metodo, parcelas)


def test_interpretar_sem_valor():
    with pytest.raises(ValueError):
        interpretar("vendinha")


def test_sugestao_aprende_com_historico(con):
    repo = RepositorioMovimentacoes(con)
    repo.salvar(Movimentacao("despesa", 300, "2026-12-01", conta(con), "Vendinha", cat(con, "Mercado"), metodo="pix"))
    assert repo.sugestao("vendinha")["categoria_id"] == cat(con, "Mercado")
    assert repo.sugestao("Vendinha da esquina")["metodo"] == "pix"
    assert repo.sugestao("farmácia") is None


def test_parcelado(con):
    repo = RepositorioMovimentacoes(con)
    criadas = repo.salvar_parcelado(
        Movimentacao("despesa", 100001, "2026-01-31", conta(con), "Notebook", cat(con, "Eletrônicos"), metodo="credito"), 3
    )
    assert [m.data for m in criadas] == ["2026-01-31", "2026-02-28", "2026-03-31"]
    assert [m.valor for m in criadas] == [33335, 33333, 33333]
    assert [m.parcela_numero for m in criadas] == [1, 2, 3]
    assert len({m.grupo_id for m in criadas}) == 1
    repo.excluir_grupo(criadas[0].grupo_id)
    assert repo.listar() == []


def test_contas_fixas(con):
    repo = RepositorioContasFixas(con)
    fixa = repo.salvar(ContaFixa("Spotify", 1190, 31, cat(con, "Assinaturas"), conta(con), "credito"))
    assert repo.situacao_mes(2026, 2) == [(fixa, None)]
    mov = repo.pagar(fixa, 2026, 2)
    assert mov.data == "2026-02-28" and mov.fixa_id == fixa.id
    assert repo.situacao_mes(2026, 2)[0][1] == mov.id
    with pytest.raises(ErroValidacao):
        repo.pagar(fixa, 2026, 2)
    repo.desfazer(fixa.id, 2026, 2)
    assert repo.situacao_mes(2026, 2)[0][1] is None


def test_cofrinho_tira_do_saldo(con):
    banco = RepositorioContas(con).salvar(Conta("Banco", saldo_inicial=100000))
    repo = RepositorioCofrinhos(con)
    viagem = repo.salvar(Cofrinho("Viagem", 300000, "2027-06-30"))
    repo.movimentar(viagem.id, banco.id, 40000, "2026-12-05")
    assert repo.guardado(viagem.id) == 40000
    assert saldo_total(con) == 60000
    assert resumo_mes(con, 2026, 12).guardado == 40000
    assert repo.por_mes(viagem, date(2026, 12, 5)) == 37143
    with pytest.raises(ErroValidacao):
        repo.movimentar(viagem.id, banco.id, -50000, "2026-12-06")
    with pytest.raises(ErroValidacao):
        repo.excluir(viagem.id)


def test_resumo_anual_e_metodo(con):
    repo = RepositorioMovimentacoes(con)
    repo.salvar(Movimentacao("receita", 200000, "2026-01-05", conta(con), "", cat(con, "Salário")))
    repo.salvar(Movimentacao("despesa", 50000, "2026-01-10", conta(con), "", cat(con, "Mercado"), metodo="pix"))
    repo.salvar(Movimentacao("despesa", 10000, "2026-01-11", conta(con), "", cat(con, "Mercado"), metodo="credito"))
    repo.salvar(Movimentacao("despesa", 20000, "2026-03-10", conta(con), "", cat(con, "Mercado"), metodo="pix"))
    m = medias([r for _, r in meses_do_ano(con, 2026)])
    assert (m.receitas, m.despesas, m.meses) == (100000, 40000, 2)
    assert por_metodo_mes(con, 2026, 1) == [("Pix", 50000), ("Crédito", 10000)]
    assert [(a, ms) for a, ms, _ in historico(con)] == [(2026, 3), (2026, 1)]


def test_previsao_e_simulacao(con):
    banco = RepositorioContas(con).salvar(Conta("Banco", saldo_inicial=100000))
    repo = RepositorioMovimentacoes(con)
    for mes in (9, 10, 11):
        repo.salvar(Movimentacao("receita", 300000, f"2026-{mes:02d}-05", banco.id, "", cat(con, "Salário")))
        repo.salvar(Movimentacao("despesa", 100000, f"2026-{mes:02d}-10", banco.id, "", cat(con, "Mercado")))
    fixa = RepositorioContasFixas(con).salvar(ContaFixa("Aluguel", 50000, 10, cat(con, "Aluguel"), banco.id))
    hoje = date(2026, 12, 1)
    base = base_mensal(con, hoje)
    assert (base.receitas, base.variaveis) == (300000, 100000)
    assert base.por_categoria == {cat(con, "Alimentação"): 100000}
    previsto = projetar(con, 2, hoje=hoje)
    saldo_hoje = 100000 + 3 * 200000
    assert previsto[0].saldo == saldo_hoje + 300000 - 50000 - 100000
    assert previsto[1].saldo == previsto[0].saldo + 150000
    simulado = projetar(con, 2, [Ajuste("corte", 50, categoria_id=cat(con, "Alimentação")), Ajuste("parcelado", 60000, mes=1, parcelas=2)], hoje=hoje)
    assert simulado[1].saldo - simulado[0].saldo == 150000 + 50000 - 30000
    assert simulado[0].saldo == previsto[0].saldo
    RepositorioContasFixas(con).pagar(fixa, 2026, 12)
    assert projetar(con, 0, hoje=date(2026, 12, 15))[0].partes["Contas fixas"] == 0


@pytest.mark.parametrize(
    "texto, data, descricao",
    [
        ("25 uber ontem", date(2026, 12, 4), "Uber"),
        ("80 mercado 12/11", date(2026, 11, 12), "Mercado"),
        ("80 mercado 12/11/25", date(2025, 11, 12), "Mercado"),
        ("10 pão dia 3", date(2026, 12, 3), "Pão"),
        ("10 pão dia 20", date(2026, 11, 20), "Pão"),
        ("4 vendinha", None, "Vendinha"),
    ],
)
def test_interpretar_datas(texto, data, descricao):
    r = interpretar(texto, hoje=date(2026, 12, 5))
    assert (r.data, r.descricao) == (data, descricao)


def test_fixa_parcelada_e_variavel(con):
    repo = RepositorioContasFixas(con)
    pc = repo.salvar(ContaFixa("Computador", 40000, 10, cat(con, "Eletrônicos"), conta(con), parcela_total=10, inicio="2026-09"))
    assert pc.parcela(2026, 12) == 4
    assert [f.descricao for f, _ in repo.situacao_mes(2027, 6)] == ["Computador"]
    assert repo.situacao_mes(2027, 7) == []
    assert repo.situacao_mes(2026, 8) == []
    seguro = repo.salvar(ContaFixa("Seguro", 18000, 15, cat(con, "Transporte"), conta(con), valor_variavel=1))
    repo.pagar(seguro, 2026, 10, 17000)
    repo.pagar(seguro, 2026, 11, 19000)
    assert repo.valor_estimado(seguro) == 18000
    assert repo.total_mes(2026, 12) == 40000 + 18000


def test_atualizar_saldo_do_cofrinho(con):
    banco = RepositorioContas(con).salvar(Conta("Banco", saldo_inicial=100000))
    repo = RepositorioCofrinhos(con)
    caixinha = repo.salvar(Cofrinho("Reserva", 500000))
    repo.atualizar_saldo(caixinha.id, 30000, banco.id, "2026-12-01", rendimento=False)
    assert repo.guardado(caixinha.id) == 30000
    assert saldo_total(con) == 100000
    repo.atualizar_saldo(caixinha.id, 30250, banco.id, "2026-12-31")
    assert repo.guardado(caixinha.id) == 30250
    assert saldo_total(con) == 100000
    assert resumo_mes(con, 2026, 12).receitas == 250


def test_zerar_e_contar_no_saldo(con):
    banco = RepositorioContas(con).salvar(Conta("Banco", saldo_inicial=100000))
    repo = RepositorioCofrinhos(con)
    reserva = repo.salvar(Cofrinho("Reserva", 500000))
    repo.movimentar(reserva.id, banco.id, 30000, "2026-12-01")
    assert saldo_total(con) == 70000
    reserva.contar_no_saldo = 1
    repo.salvar(reserva)
    assert saldo_total(con) == 100000
    assert repo.zerar(reserva.id, banco.id, "2026-12-02") == 30000
    assert repo.guardado(reserva.id) == 0 and saldo_total(con) == 100000
    viagem = repo.salvar(Cofrinho("Viagem", 500000))
    repo.movimentar(viagem.id, banco.id, 20000, "2026-12-03")
    repo.zerar(viagem.id, banco.id, "2026-12-04", devolver=False)
    assert repo.guardado(viagem.id) == 0 and saldo_total(con) == 80000


def test_guardar_e_tirar_sem_mexer_na_conta(con):
    banco = RepositorioContas(con).salvar(Conta("Banco", saldo_inicial=100000))
    repo = RepositorioCofrinhos(con)
    caixinha = repo.salvar(Cofrinho("Presente", 50000))
    repo.movimentar(caixinha.id, banco.id, 20000, "2026-12-01", afeta_conta=False)
    assert repo.guardado(caixinha.id) == 20000
    assert saldo_total(con) == 100000
    assert resumo_mes(con, 2026, 12).guardado == 0
    repo.movimentar(caixinha.id, banco.id, -5000, "2026-12-02", afeta_conta=False)
    assert repo.guardado(caixinha.id) == 15000 and saldo_total(con) == 100000
    with pytest.raises(ErroValidacao):
        repo.movimentar(caixinha.id, banco.id, -50000, "2026-12-03", afeta_conta=False)


def test_previsao_com_salario_ja_recebido_e_cofrinhos(con):
    banco = RepositorioContas(con).salvar(Conta("Banco", saldo_inicial=0))
    repo = RepositorioMovimentacoes(con)
    for mes in (9, 10, 11):
        repo.salvar(Movimentacao("receita", 300000, f"2026-{mes:02d}-05", banco.id, "", cat(con, "Salário")))
        repo.salvar(Movimentacao("receita", 50000, f"2026-{mes:02d}-06", banco.id, "", cat(con, "Renda extra")))
        repo.salvar(Movimentacao("despesa", 100000, f"2026-{mes:02d}-10", banco.id, "", cat(con, "Mercado")))
    repo.salvar(Movimentacao("receita", 290000, "2026-12-05", banco.id, "", cat(con, "Salário")))
    caixinha = RepositorioCofrinhos(con).salvar(Cofrinho("Reserva", 1000000, "2027-12-01"))
    RepositorioCofrinhos(con).movimentar(caixinha.id, banco.id, 200000, "2026-12-06")
    hoje = date(2026, 12, 7)
    base = base_mensal(con, hoje)
    assert (base.salario, base.extras) == (300000, 50000)
    p = projetar(con, 1, hoje=hoje)
    assert p[0].partes["Salário"] == 0
    assert p[0].inicio == 3 * 250000 + 290000
    assert p[1].partes["Salário"] == 300000 and p[1].partes["Outras entradas"] == 0
    so_contas = projetar(con, 1, hoje=hoje, somar_cofrinhos=False)
    assert so_contas[0].inicio == p[0].inicio - 200000
    assert "Guardar nos cofrinhos" in so_contas[1].partes
    com_extras = projetar(con, 1, hoje=hoje, contar_extras=True, renda=400000)
    assert com_extras[1].partes["Salário"] == 400000 and com_extras[1].partes["Outras entradas"] == 50000
