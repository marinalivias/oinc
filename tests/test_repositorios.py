import pytest

from oinc.db.conexao import conectar
from oinc.erros import ErroValidacao
from oinc.modelos import Categoria, Conta, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes


def categoria(con, nome):
    return next(c for c in RepositorioCategorias(con).listar() if c.nome == nome)


def test_semear_cria_padroes_uma_vez(tmp_path):
    caminho = tmp_path / "teste.db"
    con = conectar(caminho)
    total = len(RepositorioCategorias(con).listar())
    con.close()
    con = conectar(caminho)
    assert len(RepositorioCategorias(con).listar()) == total
    assert [c.nome for c in RepositorioContas(con).listar()] == ["Carteira"]


def test_ids_padrao_iguais_em_bancos_diferentes():
    a = {c.nome: c.id for c in RepositorioCategorias(conectar(":memory:")).listar()}
    b = {c.nome: c.id for c in RepositorioCategorias(conectar(":memory:")).listar()}
    assert a == b


def test_salvar_e_editar_conta(con):
    repo = RepositorioContas(con)
    conta = repo.salvar(Conta(nome="  Nubank ", tipo="corrente", saldo_inicial=1000))
    assert repo.obter(conta.id).nome == "Nubank"
    conta.nome = "Nu"
    repo.salvar(conta)
    assert repo.obter(conta.id).nome == "Nu"


def test_conta_sem_nome(con):
    with pytest.raises(ErroValidacao):
        RepositorioContas(con).salvar(Conta(nome=" "))


def test_exclusao_e_logica(con):
    repo = RepositorioContas(con)
    conta = repo.salvar(Conta(nome="Poupanca", tipo="poupanca"))
    repo.excluir(conta.id)
    assert repo.obter(conta.id) is None
    linha = con.execute("SELECT excluido FROM conta WHERE id = ?", (conta.id,)).fetchone()
    assert linha["excluido"] == 1


def test_nao_exclui_conta_com_movimentacao(con):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco"))
    RepositorioMovimentacoes(con).salvar(
        Movimentacao("despesa", 100, "2026-12-01", conta.id, categoria_id=categoria(con, "Mercado").id)
    )
    with pytest.raises(ErroValidacao):
        RepositorioContas(con).excluir(conta.id)


def test_categoria_tres_niveis(con):
    repo = RepositorioCategorias(con)
    mercado = categoria(con, "Mercado")
    with pytest.raises(ErroValidacao):
        repo.salvar(Categoria(nome="Hortifruti", tipo="despesa", pai_id=mercado.id))


def test_categoria_pai_de_outro_tipo(con):
    with pytest.raises(ErroValidacao):
        RepositorioCategorias(con).salvar(
            Categoria(nome="Bonus", tipo="receita", pai_id=categoria(con, "Moradia").id)
        )


def test_nao_exclui_categoria_com_filhas(con):
    with pytest.raises(ErroValidacao):
        RepositorioCategorias(con).excluir(categoria(con, "Moradia").id)


def test_movimentacao_categoria_do_tipo_errado(con):
    conta = RepositorioContas(con).listar()[0]
    with pytest.raises(ErroValidacao):
        RepositorioMovimentacoes(con).salvar(
            Movimentacao("receita", 100, "2026-12-01", conta.id, categoria_id=categoria(con, "Mercado").id)
        )


def test_transferencia_para_mesma_conta(con):
    conta = RepositorioContas(con).listar()[0]
    with pytest.raises(ErroValidacao):
        RepositorioMovimentacoes(con).salvar(
            Movimentacao("transferencia", 100, "2026-12-01", conta.id, conta_destino_id=conta.id)
        )


def test_valor_zero(con):
    conta = RepositorioContas(con).listar()[0]
    with pytest.raises(ErroValidacao):
        RepositorioMovimentacoes(con).salvar(
            Movimentacao("despesa", 0, "2026-12-01", conta.id, categoria_id=categoria(con, "Mercado").id)
        )


def test_listar_mes(con):
    conta = RepositorioContas(con).listar()[0]
    repo = RepositorioMovimentacoes(con)
    mercado = categoria(con, "Mercado").id
    repo.salvar(Movimentacao("despesa", 100, "2026-11-30", conta.id, categoria_id=mercado))
    repo.salvar(Movimentacao("despesa", 200, "2026-12-01", conta.id, categoria_id=mercado))
    repo.salvar(Movimentacao("despesa", 300, "2026-12-31", conta.id, categoria_id=mercado))
    repo.salvar(Movimentacao("despesa", 400, "2027-01-01", conta.id, categoria_id=mercado))
    linhas = repo.listar_mes(2026, 12)
    assert [l["valor"] for l in linhas] == [300, 200]
    assert linhas[0]["categoria_pai_nome"] == "Alimentação"


def test_mescla_categorias_antigas_sem_acento(tmp_path):
    from oinc.db.padroes import id_fixo
    from oinc.util import agora

    caminho = tmp_path / "antigo.db"
    con = conectar(caminho)
    momento = agora()
    antigo = id_fixo("categoria", "Alimentacao")
    filha = id_fixo("categoria", "Alimentacao", "Mercado")
    with con:
        con.execute(
            "INSERT INTO categoria (id, nome, tipo, cor, criado_em, atualizado_em) VALUES (?, 'Alimentacao', 'despesa', '#EF6C00', ?, ?)",
            (antigo, momento, momento),
        )
        con.execute(
            "INSERT INTO categoria (id, nome, tipo, pai_id, cor, criado_em, atualizado_em) VALUES (?, 'Mercado', 'despesa', ?, '#EF6C00', ?, ?)",
            (filha, antigo, momento, momento),
        )
    conta = RepositorioContas(con).listar()[0]
    RepositorioMovimentacoes(con).salvar(Movimentacao("despesa", 400, "2026-12-05", conta.id, "Vendinha", filha))
    con.close()
    con = conectar(caminho)
    nomes = [c.nome for c in RepositorioCategorias(con).listar()]
    assert "Alimentacao" not in nomes and nomes.count("Mercado") == 1
    mov = RepositorioMovimentacoes(con).listar()[0]
    assert mov.categoria_id == id_fixo("categoria", "Alimentação", "Mercado")
    assert "Outras entradas" in nomes
