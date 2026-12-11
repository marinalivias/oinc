from datetime import date

import pytest

from oinc.erros import ErroValidacao
from oinc.modelos import Conta, ContaFixa, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos import troca
from oinc.servicos.planos import (
    Cenario,
    Meta,
    avaliar_meta,
    cenarios,
    metas,
    orcamento_mes,
    posso_comprar,
    salvar_cenario,
    salvar_meta,
)
from oinc.servicos.previsao import Ajuste, projetar
from oinc.db.conexao import conectar

HOJE = date(2026, 6, 10)


def categoria(con, nome):
    return next(c for c in RepositorioCategorias(con).listar() if c.nome == nome)


@pytest.fixture
def conta(con):
    return RepositorioContas(con).salvar(Conta(nome="Banco Teste", saldo_inicial=100000))


def test_reajuste_de_conta_fixa(con, conta):
    repo = RepositorioContasFixas(con)
    fixa = repo.salvar(
        ContaFixa(
            descricao="Curso",
            valor=40000,
            dia=5,
            categoria_id=categoria(con, "Mercado").id,
            conta_id=conta.id,
            reajuste_valor=50000,
            reajuste_inicio="2027-01",
        )
    )
    assert repo.valor_estimado(fixa, 2026, 12) == 40000
    assert repo.valor_estimado(fixa, 2027, 1) == 50000
    assert repo.total_mes(2027, 3) == 50000


def test_reajuste_sem_mes(con, conta):
    with pytest.raises(ErroValidacao):
        RepositorioContasFixas(con).salvar(
            ContaFixa(descricao="Curso", valor=100, dia=5, categoria_id=categoria(con, "Mercado").id, conta_id=conta.id, reajuste_valor=200)
        )


def test_salvar_e_ler_metas_e_cenarios(con):
    salvar_meta(con, Meta("Reserva", 500000, 2099, 7))
    assert [(m.nome, m.valor, m.mes) for m in metas(con)] == [("Reserva", 500000, 7)]
    salvar_cenario(con, Cenario("Notebook", [Ajuste("parcelado", 300000, mes=1, parcelas=10, descricao="Notebook")]))
    lido = cenarios(con)[0]
    assert lido.nome == "Notebook"
    assert lido.ajustes[0].parcelas == 10


def test_meta_no_passado(con):
    with pytest.raises(ErroValidacao):
        salvar_meta(con, Meta("Velha", 1000, 2000, 1))


def test_avaliar_meta(con, conta):
    previstos = projetar(con, 6, hoje=HOJE)
    situacao = avaliar_meta(Meta("Reserva", 200000, 2026, 9), previstos)
    assert situacao.previsto == 100000
    assert situacao.falta == 100000
    assert not situacao.chega
    assert situacao.por_mes == 25000


def test_posso_comprar(con, conta):
    assert posso_comprar(con, 50000, hoje=HOJE).agora_ok
    resposta = posso_comprar(con, 300000, 3, hoje=HOJE)
    assert not resposta.agora_ok
    assert resposta.menor_saldo < 0


def test_orcamento(con, conta):
    mercado = categoria(con, "Mercado")
    pai = RepositorioCategorias(con).obter(mercado.pai_id) if mercado.pai_id else mercado
    pai.limite = 40000
    RepositorioCategorias(con).salvar(pai)
    RepositorioMovimentacoes(con).salvar(
        Movimentacao(tipo="despesa", valor=30000, data="2026-06-05", conta_id=conta.id, categoria_id=mercado.id)
    )
    item = next(i for i in orcamento_mes(con, 2026, 6) if i.categoria_id == pai.id)
    assert item.gasto == 30000
    assert item.parte == 0.75


def test_planos_vao_na_exportacao(con):
    salvar_meta(con, Meta("Reserva", 500000, 2099, 7))
    outro = conectar(":memory:")
    troca.importar(outro, troca.ler(troca.para_bytes(troca.exportar(con))))
    assert [m.nome for m in metas(outro)] == ["Reserva"]


def test_previsao_soma_rendimento_da_conta(con):
    repo = RepositorioContas(con)
    reserva = repo.salvar(Conta(nome="Reserva", tipo="investimento", saldo_inicial=100000, rendimento=1.0))
    sem = projetar(con, 2, hoje=HOJE)
    assert sem[1].partes["Rendimentos"] == 1000
    assert sem[2].partes["Rendimentos"] == 1010
    reserva.tipo = "cartao"
    reserva.dia_fechamento, reserva.dia_vencimento = 1, 10
    repo.salvar(reserva)
    assert repo.obter(reserva.id).rendimento is None


def test_rendimento_fora_do_limite(con):
    with pytest.raises(ErroValidacao):
        RepositorioContas(con).salvar(Conta(nome="Errada", rendimento=12))


def test_previsao_soma_rendimento_do_cofrinho(con, conta):
    from oinc.modelos import Cofrinho
    from oinc.repositorios.cofrinhos import RepositorioCofrinhos

    repo = RepositorioCofrinhos(con)
    viagem = repo.salvar(Cofrinho(nome="Viagem", meta=500000, rendimento=1.0))
    repo.movimentar(viagem.id, conta.id, 50000, "2026-06-01")
    previstos = projetar(con, 1, hoje=HOJE)
    assert previstos[1].partes["Rendimentos"] == 500
    sem_cofrinhos = projetar(con, 1, hoje=HOJE, somar_cofrinhos=False)
    assert "Rendimentos" not in sem_cofrinhos[1].partes
