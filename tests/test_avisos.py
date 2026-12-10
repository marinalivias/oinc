from datetime import date

from oinc.modelos import Conta, ContaFixa, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.avisos import avisos

HOJE = date(2026, 6, 10)


def categoria(con, nome):
    return next(c for c in RepositorioCategorias(con).listar() if c.nome == nome)


def test_avisos_de_contas_fatura_e_limite(con):
    contas = RepositorioContas(con)
    banco = contas.salvar(Conta(nome="Banco Teste", saldo_inicial=500000))
    cartao = contas.salvar(Conta(nome="Cartão Teste", tipo="cartao", dia_fechamento=3, dia_vencimento=12))
    fixas = RepositorioContasFixas(con)
    fixas.salvar(ContaFixa("Aluguel", 100000, 5, categoria(con, "Aluguel").id, banco.id))
    fixas.salvar(ContaFixa("Internet", 9000, 11, categoria(con, "Contas da casa").id, banco.id))
    fixas.salvar(ContaFixa("Academia", 8000, 25, categoria(con, "Lazer").id, banco.id))
    mercado = categoria(con, "Mercado")
    pai = RepositorioCategorias(con).obter(mercado.pai_id)
    pai.limite = 10000
    RepositorioCategorias(con).salvar(pai)
    movs = RepositorioMovimentacoes(con)
    movs.salvar(Movimentacao(tipo="despesa", valor=12000, data="2026-06-02", conta_id=banco.id, categoria_id=mercado.id))
    movs.salvar(Movimentacao(tipo="despesa", valor=5000, data="2026-05-20", conta_id=cartao.id, categoria_id=mercado.id, metodo="credito"))

    lista = {a.titulo: a for a in avisos(con, HOJE)}
    assert lista["Aluguel atrasada"].urgente
    assert lista["Internet"].texto.endswith("vence amanhã")
    assert "Academia" not in lista
    assert lista["Fatura Cartão Teste"].texto == "R$ 50,00, vence em 2 dias"
    assert f"{pai.nome} passou do limite" in lista
    assert list(lista.values())[0].urgente


def test_lembretes_na_vespera_e_no_dia(con):
    from datetime import datetime

    from oinc.servicos.avisos import lembretes

    banco = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    RepositorioContasFixas(con).salvar(ContaFixa("Internet", 9000, 20, categoria(con, "Contas da casa").id, banco.id))
    lista = lembretes(con, datetime(2026, 6, 10, 12, 0))
    junho = [l for l in lista if l.quando.month == 6]
    assert [(l.quando.day, l.quando.hour, l.texto) for l in junho] == [(19, 9, "R$ 90,00, vence amanhã"), (20, 9, "R$ 90,00, vence hoje")]
    assert any(l.quando.month == 7 for l in lista)


def test_marcar_como_lido(con):
    from oinc.servicos.avisos import lidos, marcar_lido

    banco = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    RepositorioContasFixas(con).salvar(ContaFixa("Aluguel", 100000, 5, categoria(con, "Aluguel").id, banco.id))
    lista = avisos(con, HOJE)
    chave = lista[0].chave
    marcar_lido(chave, True, lista)
    assert chave in lidos()
    marcar_lido(chave, False, lista)
    assert chave not in lidos()
