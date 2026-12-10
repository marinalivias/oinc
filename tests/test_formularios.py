import pytest

from oinc.modelos import Cofrinho, Conta, ContaFixa
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.cofrinhos import RepositorioCofrinhos
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.telas import componentes


class Pagina:
    def __init__(self):
        self.dialogos = []
        self.overlay = []
        self.services = []
        self.width = 360

    def show_dialog(self, dialogo):
        self.dialogos.append(dialogo)

    def pop_dialog(self):
        pass

    def update(self):
        pass

    def run_task(self, *args):
        pass


@pytest.mark.parametrize("celular", [False, True])
def test_todos_os_formularios_abrem(con, celular, monkeypatch):
    from oinc.telas.cartoes import TelaCartoes
    from oinc.telas.categorias import TelaCategorias
    from oinc.telas.cofrinhos import TelaCofrinhos
    from oinc.telas.contas import TelaContas
    from oinc.telas.inicio import TelaInicio
    from oinc.telas.movimentacoes import FormularioMovimentacao
    from oinc.telas.planejamento import TelaPlanejamento

    monkeypatch.setitem(componentes.COMPACTO, "ativo", celular)
    contas = RepositorioContas(con)
    conta = contas.salvar(Conta(nome="Banco Teste", saldo_inicial=10000))
    contas.salvar(Conta(nome="Outro Banco"))
    cofrinho = RepositorioCofrinhos(con).salvar(Cofrinho(nome="Viagem", meta=50000))
    mercado = next(c for c in RepositorioCategorias(con).listar() if c.nome == "Mercado")
    fixa = RepositorioContasFixas(con).salvar(ContaFixa("Internet", 9000, 10, mercado.id, conta.id))

    pagina = Pagina()
    planejamento = TelaPlanejamento(pagina, con)
    tela_contas = TelaContas(pagina, con)
    cofrinhos = TelaCofrinhos(pagina, con)
    inicio = TelaInicio(pagina, con)
    abrir = [
        planejamento.formulario_fixa,
        lambda: planejamento.formulario_fixa(fixa),
        planejamento.formulario_meta,
        planejamento.novo_cenario,
        tela_contas.abrir_formulario,
        lambda: tela_contas.abrir_formulario(conta),
        lambda: tela_contas.atualizar_saldo(conta, 10000),
        tela_contas.transferir,
        cofrinhos.formulario,
        lambda: cofrinhos.movimentar(cofrinho, 1),
        lambda: cofrinhos.atualizar_saldo(cofrinho),
        TelaCartoes(pagina, con).formulario,
        TelaCategorias(pagina, con).abrir_formulario,
        lambda: FormularioMovimentacao(pagina, con, lambda: None).abrir(),
        lambda: (inicio.recarregar(), inicio.abrir_avisos()),
    ]
    for funcao in abrir:
        funcao()
    assert len(pagina.dialogos) == len(abrir)
