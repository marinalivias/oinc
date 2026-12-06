import json
import time
from datetime import date

import pytest

from oinc.db.conexao import conectar
from oinc.modelos import Categoria, Cofrinho, Conta, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.cofrinhos import RepositorioCofrinhos
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos import troca


def categoria(con, nome):
    return next(c for c in RepositorioCategorias(con).listar() if c.nome == nome)


def gasto(con, conta_id, valor, data, descricao="padaria", origem=None):
    return RepositorioMovimentacoes(con).salvar(
        Movimentacao(
            tipo="despesa",
            valor=valor,
            data=data,
            conta_id=conta_id,
            descricao=descricao,
            categoria_id=categoria(con, "Mercado").id,
            origem_id=origem,
        )
    )


def ida_e_volta(origem, destino, inicio=None, fim=None):
    conteudo = troca.para_bytes(troca.exportar(origem, inicio, fim))
    return troca.importar(destino, troca.ler(conteudo))


def descricoes(con):
    return sorted(m.descricao for m in RepositorioMovimentacoes(con).listar())


@pytest.fixture
def celular():
    con = conectar(":memory:")
    yield con
    con.close()


def test_exporta_so_o_periodo(con):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    gasto(con, conta.id, 500, "2026-03-10", "marco")
    gasto(con, conta.id, 700, "2026-04-02", "abril")
    dados = troca.exportar(con, date(2026, 4, 1), date(2026, 4, 30))
    assert [m["descricao"] for m in dados["tabelas"]["movimentacao"]] == ["abril"]
    assert any(c["nome"] == "Banco Teste" for c in dados["tabelas"]["conta"])
    assert troca.nome_arquivo(date(2026, 4, 1), date(2026, 4, 30)) == "oinc-2026-04-01-a-2026-04-30.json"


def test_importa_em_outro_aparelho(con, celular):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco Teste", saldo_inicial=10000))
    gasto(con, conta.id, 450, "2026-05-03", "lanche")
    resultado = ida_e_volta(con, celular)
    assert resultado.novos["movimentacao"] == 1
    assert descricoes(celular) == ["lanche"]
    copia = RepositorioContas(celular).obter(conta.id)
    assert copia.saldo_inicial == 10000


def test_importar_de_novo_nao_duplica(con, celular):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    gasto(con, conta.id, 450, "2026-05-03", "lanche")
    ida_e_volta(con, celular)
    resultado = ida_e_volta(con, celular)
    assert resultado.total_novos == 0
    assert resultado.total_atualizados == 0
    assert descricoes(celular) == ["lanche"]


def test_ida_e_volta_junta_os_dois_lados(con, celular):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    gasto(con, conta.id, 450, "2026-05-03", "do pc")
    ida_e_volta(con, celular)
    gasto(celular, conta.id, 300, "2026-05-04", "do celular")
    ida_e_volta(celular, con)
    assert descricoes(con) == ["do celular", "do pc"]


def test_edicao_mais_nova_vence(con, celular):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    mov = gasto(con, conta.id, 450, "2026-05-03", "lanche")
    ida_e_volta(con, celular)
    time.sleep(0.005)
    repo = RepositorioMovimentacoes(celular)
    editado = repo.obter(mov.id)
    editado.valor = 999
    repo.salvar(editado)
    resultado = ida_e_volta(celular, con)
    assert resultado.atualizados["movimentacao"] == 1
    assert RepositorioMovimentacoes(con).obter(mov.id).valor == 999
    resultado = ida_e_volta(con, celular)
    assert resultado.total_atualizados == 0


def test_exclusao_passa_para_o_outro_lado(con, celular):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    mov = gasto(con, conta.id, 450, "2026-05-03", "lanche")
    ida_e_volta(con, celular)
    time.sleep(0.005)
    RepositorioMovimentacoes(celular).excluir(mov.id)
    ida_e_volta(celular, con)
    assert descricoes(con) == []


def test_conta_com_mesmo_nome_nao_duplica(con, celular):
    pc = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    outra = RepositorioContas(celular).salvar(Conta(nome="banco teste"))
    gasto(celular, outra.id, 300, "2026-05-04", "do celular")
    ida_e_volta(celular, con)
    contas = [c for c in RepositorioContas(con).listar() if c.nome.lower() == "banco teste"]
    assert [c.id for c in contas] == [pc.id]
    assert RepositorioMovimentacoes(con).listar()[0].conta_id == pc.id


def test_mesmo_extrato_importado_nos_dois_lados(con, celular):
    a = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    b = RepositorioContas(celular).salvar(Conta(nome="Banco Teste"))
    gasto(con, a.id, 450, "2026-05-03", "lanche", origem="banco|123")
    gasto(celular, b.id, 450, "2026-05-03", "lanche", origem="banco|123")
    ida_e_volta(celular, con)
    assert descricoes(con) == ["lanche"]


def test_cofrinhos_vao_junto(con, celular):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    repo = RepositorioCofrinhos(con)
    cofrinho = repo.salvar(Cofrinho(nome="Viagem", meta=100000))
    repo.movimentar(cofrinho.id, conta.id, 5000, "2026-05-05")
    ida_e_volta(con, celular)
    assert RepositorioCofrinhos(celular).guardado(cofrinho.id) == 5000


def test_arquivo_invalido():
    with pytest.raises(troca.ErroTroca):
        troca.ler(b"nao e json")
    with pytest.raises(troca.ErroTroca):
        troca.ler(json.dumps({"app": "outro", "tabelas": {}}).encode())
    with pytest.raises(troca.ErroTroca):
        troca.ler(json.dumps({"app": "oinc", "formato": 99, "tabelas": {}}).encode())


def test_resumo_em_texto(con, celular):
    conta = RepositorioContas(con).salvar(Conta(nome="Banco Teste"))
    gasto(con, conta.id, 450, "2026-05-03", "lanche")
    texto = troca.resumo(ida_e_volta(con, celular))
    assert "Lançamentos: 1 novo" in texto
    assert troca.resumo(ida_e_volta(con, celular)).startswith("Nada mudou")


def carteira(con):
    return next(c for c in RepositorioContas(con).listar() if c.tipo == "dinheiro" or c.nome == "Banco Rosa")


def test_conta_padrao_renomeada_vence_aparelho_novo():
    pc = conectar(":memory:")
    conta = carteira(pc)
    conta.nome, conta.tipo, conta.saldo_inicial = "Banco Rosa", "corrente", 50000
    RepositorioContas(pc).salvar(conta)
    gasto(pc, conta.id, 1200, "2026-03-02")
    time.sleep(0.01)
    celular = conectar(":memory:")
    ida_e_volta(pc, celular)
    nomes = [c.nome for c in RepositorioContas(celular).listar()]
    assert "Banco Rosa" in nomes
    assert "Carteira" not in nomes
    assert RepositorioContas(celular).obter(conta.id).saldo_inicial == 50000


def test_padrao_antigo_do_celular_e_consertado():
    pc = conectar(":memory:")
    conta = carteira(pc)
    conta.nome = "Banco Rosa"
    RepositorioContas(pc).salvar(conta)
    time.sleep(0.01)
    celular = conectar(":memory:")
    depois = "2999-01-01T00:00:00.000+00:00"
    celular.execute("UPDATE conta SET criado_em = ?, atualizado_em = ? WHERE id = ?", (depois, depois, conta.id))
    celular.commit()
    from oinc.db.padroes import semear

    semear(celular)
    ida_e_volta(pc, celular)
    assert RepositorioContas(celular).obter(conta.id).nome == "Banco Rosa"


def test_mesma_origem_com_valores_diferentes_nao_se_juntam():
    pc = conectar(":memory:")
    conta = RepositorioContas(pc).salvar(Conta(nome="Banco Rosa"))
    gasto(pc, conta.id, 2798, "2026-03-03", "loja", origem="extrato|42")
    RepositorioMovimentacoes(pc).salvar(
        Movimentacao(tipo="receita", valor=1399, data="2026-03-17", conta_id=conta.id, descricao="loja", categoria_id=categoria(pc, "Estornos").id, origem_id="extrato|42")
    )
    celular = conectar(":memory:")
    ida_e_volta(pc, celular)
    valores = sorted(m.valor for m in RepositorioMovimentacoes(celular).listar())
    assert valores == [1399, 2798]


def test_categoria_excluida_no_arquivo_nao_apaga_a_ativa():
    pc = conectar(":memory:")
    repo = RepositorioCategorias(pc)
    velha = repo.salvar(Categoria(nome="Mercado", pai_id=categoria(pc, "Alimentação").id))
    repo.excluir(velha.id)
    celular = conectar(":memory:")
    ida_e_volta(pc, celular)
    assert any(c.nome == "Mercado" for c in RepositorioCategorias(celular).listar())
