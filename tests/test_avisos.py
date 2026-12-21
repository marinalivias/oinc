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
    assert lista["Internet"].texto == "Vence amanhã"
    assert "Academia" not in lista
    assert lista["Fatura Cartão Teste"].texto == "Vence em 2 dias"
    assert all("R$" not in a.texto for a in lista.values())
    assert f"{pai.nome} passou do limite" in lista
    assert list(lista.values())[0].urgente


def test_lembretes_na_vespera_e_no_dia(con):
    from datetime import datetime

    from oinc.servicos.avisos import lembretes

    banco = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    RepositorioContasFixas(con).salvar(ContaFixa("Internet", 9000, 20, categoria(con, "Contas da casa").id, banco.id))
    lista = lembretes(con, datetime(2026, 6, 10, 12, 0))
    junho = [l for l in lista if l.quando.month == 6]
    antes = [(l.quando.day, l.quando.hour, l.texto) for l in junho if "atrasada" not in l.titulo]
    assert antes == [(17, 9, "Vence em 3 dias"), (19, 9, "Vence amanhã"), (20, 9, "Vence hoje")]
    atrasos = [(l.quando.day, l.titulo, l.texto) for l in junho if "atrasada" in l.titulo]
    assert atrasos[0] == (21, "Internet atrasada", "Venceu ontem")
    assert len(atrasos) == 7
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


def test_lembrete_de_conta_ja_atrasada(con):
    from datetime import datetime

    from oinc.servicos.avisos import lembretes

    banco = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    RepositorioContasFixas(con).salvar(ContaFixa("Aluguel", 100000, 5, categoria(con, "Aluguel").id, banco.id))
    lista = [l for l in lembretes(con, datetime(2026, 6, 10, 12, 0)) if l.quando.month == 6 and "atrasada" in l.titulo]
    assert [(l.quando.day, l.texto) for l in lista] == [(11, "Venceu há 6 dias"), (12, "Venceu há 7 dias")]
