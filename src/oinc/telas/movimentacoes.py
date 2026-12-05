import sqlite3
from datetime import date

import flet as ft

from oinc.erros import ErroValidacao
from oinc.modelos import Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.telas.componentes import (
    COR_DESPESA,
    COR_RECEITA,
    CampoData,
    SeletorMes,
    avisar,
    confirmar,
    titulo,
    vazio,
)
from oinc.util import formatar, formatar_data, para_centavos

TODAS = "todas"


class FormularioMovimentacao:
    def __init__(self, page: ft.Page, con: sqlite3.Connection, ao_salvar, mov: Movimentacao | None = None):
        self.page = page
        self.con = con
        self.ao_salvar = ao_salvar
        self.mov = mov
        self.contas = RepositorioContas(con).listar()
        self.categorias = RepositorioCategorias(con)

        tipo = mov.tipo if mov else "despesa"
        self.tipo = ft.SegmentedButton(
            segments=[
                ft.Segment("despesa", label=ft.Text("Despesa")),
                ft.Segment("receita", label=ft.Text("Receita")),
                ft.Segment("transferencia", label=ft.Text("Transferencia")),
            ],
            selected=[tipo],
            on_change=self.mudar_tipo,
        )
        self.valor = ft.TextField(
            label="Valor",
            prefix=ft.Text("R$ "),
            keyboard_type=ft.KeyboardType.NUMBER,
            value=formatar(mov.valor).removeprefix("R$ ") if mov else "",
            autofocus=True,
        )
        self.data = CampoData(page, date.fromisoformat(mov.data) if mov else None)
        self.descricao = ft.TextField(label="Descricao", value=mov.descricao if mov else "", expand=True)
        opcoes_conta = [ft.DropdownOption(key=c.id, text=c.nome) for c in self.contas]
        self.conta = ft.Dropdown(
            label="Conta",
            options=opcoes_conta,
            value=mov.conta_id if mov else (self.contas[0].id if self.contas else None),
            expand=True,
        )
        self.destino = ft.Dropdown(
            label="Para a conta",
            options=[ft.DropdownOption(key=c.id, text=c.nome) for c in self.contas],
            value=mov.conta_destino_id if mov else None,
            expand=True,
        )
        self.categoria = ft.Dropdown(label="Categoria", expand=True, enable_filter=True, editable=True)
        self.linha_destino = ft.Row([self.destino])
        self.linha_categoria = ft.Row([self.categoria])
        self.preencher_categorias(tipo, mov.categoria_id if mov else None)
        self.ajustar_campos(tipo)

        self.dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar lancamento" if mov else "Novo lancamento"),
            content=ft.Container(
                ft.Column(
                    [
                        self.tipo,
                        ft.Row([ft.Container(self.valor, expand=True), ft.Container(self.data, expand=True)]),
                        ft.Row([self.descricao]),
                        ft.Row([self.conta]),
                        self.linha_destino,
                        self.linha_categoria,
                    ],
                    tight=True,
                    spacing=14,
                ),
                width=480,
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Salvar", on_click=self.salvar),
            ],
        )

    def abrir(self) -> None:
        self.page.show_dialog(self.dialogo)

    def tipo_atual(self) -> str:
        return self.tipo.selected[0]

    def preencher_categorias(self, tipo: str, selecionada: str | None = None) -> None:
        if tipo == "transferencia":
            self.categoria.options = []
            self.categoria.value = None
            return
        opcoes = []
        for pai, filhas in self.categorias.em_arvore(tipo):
            opcoes.append(ft.DropdownOption(key=pai.id, text=pai.nome))
            opcoes += [ft.DropdownOption(key=f.id, text=f"{pai.nome} / {f.nome}") for f in filhas]
        self.categoria.options = opcoes
        chaves = {o.key for o in opcoes}
        self.categoria.value = selecionada if selecionada in chaves else None

    def ajustar_campos(self, tipo: str) -> None:
        self.linha_destino.visible = tipo == "transferencia"
        self.linha_categoria.visible = tipo != "transferencia"
        self.conta.label = "Da conta" if tipo == "transferencia" else "Conta"

    def mudar_tipo(self, _):
        tipo = self.tipo_atual()
        self.preencher_categorias(tipo)
        self.ajustar_campos(tipo)
        self.dialogo.update()

    def salvar(self, _):
        self.valor.error = None
        self.data.error = None
        try:
            valor = para_centavos(self.valor.value)
        except ValueError:
            self.valor.error = "Valor invalido"
            self.dialogo.update()
            return
        try:
            data = self.data.data_iso()
        except ValueError:
            self.data.error = "Data invalida"
            self.dialogo.update()
            return

        mov = Movimentacao(
            tipo=self.tipo_atual(),
            valor=valor,
            data=data,
            conta_id=self.conta.value,
            descricao=self.descricao.value,
            categoria_id=self.categoria.value,
            conta_destino_id=self.destino.value,
        )
        if self.mov:
            mov.id = self.mov.id
        try:
            RepositorioMovimentacoes(self.con).salvar(mov)
        except ErroValidacao as erro:
            avisar(self.page, str(erro), erro=True)
            return
        self.page.pop_dialog()
        self.ao_salvar()


class TelaMovimentacoes(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, spacing=16)
        self._page = page
        self.con = con
        self.repo = RepositorioMovimentacoes(con)
        self.seletor = SeletorMes(lambda *_: self.recarregar())
        self.filtro_conta = ft.Dropdown(
            label="Conta",
            width=220,
            value=TODAS,
            on_select=lambda _: self.recarregar(),
        )
        self.lista = ft.ListView(expand=True, spacing=2)
        self.totais = ft.Text(color=ft.Colors.ON_SURFACE_VARIANT)
        self.controls = [
            ft.Row(
                [
                    titulo("Lancamentos"),
                    ft.FilledButton("Nova", icon=ft.Icons.ADD, on_click=lambda _: self.abrir_formulario()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Row([self.seletor, self.filtro_conta], wrap=True, spacing=16),
            self.totais,
            self.lista,
        ]

    def abrir_formulario(self, mov: Movimentacao | None = None) -> None:
        if not RepositorioContas(self.con).listar():
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        FormularioMovimentacao(self._page, self.con, self.recarregar, mov).abrir()

    def excluir(self, id: str) -> None:
        def executar():
            self.repo.excluir(id)
            self.recarregar()
            avisar(self._page, "Lancamento excluido")

        confirmar(self._page, "Excluir lancamento", "Deseja excluir esse lancamento?", executar)

    def item(self, m: dict) -> ft.ListTile:
        conta_filtrada = self.filtro_conta.value if self.filtro_conta.value != TODAS else None
        if m["tipo"] == "transferencia":
            cor = ft.Colors.OUTLINE
            icone = ft.Icons.SWAP_HORIZ
            categoria = "Transferencia"
            contas = f"{m['conta_nome']} para {m['conta_destino_nome']}"
            entrada = conta_filtrada == m["conta_destino_id"]
            valor = formatar(m["valor"] if entrada else -m["valor"]) if conta_filtrada else formatar(m["valor"])
            cor_valor = None if not conta_filtrada else (COR_RECEITA if entrada else COR_DESPESA)
        else:
            cor = m["categoria_cor"]
            icone = ft.Icons.ARROW_UPWARD if m["tipo"] == "receita" else ft.Icons.ARROW_DOWNWARD
            categoria = m["categoria_nome"]
            if m["categoria_pai_nome"]:
                categoria = f"{m['categoria_pai_nome']} / {categoria}"
            contas = m["conta_nome"]
            sinal = 1 if m["tipo"] == "receita" else -1
            valor = formatar(sinal * m["valor"], sinal=True)
            cor_valor = COR_RECEITA if m["tipo"] == "receita" else COR_DESPESA

        mov = Movimentacao(
            tipo=m["tipo"],
            valor=m["valor"],
            data=m["data"],
            conta_id=m["conta_id"],
            descricao=m["descricao"],
            categoria_id=m["categoria_id"],
            conta_destino_id=m["conta_destino_id"],
            id=m["id"],
        )
        return ft.ListTile(
            leading=ft.Container(
                ft.Icon(icone, size=18, color=cor),
                width=38,
                height=38,
                border_radius=12,
                bgcolor=ft.Colors.with_opacity(0.18, cor),
                alignment=ft.Alignment.CENTER,
            ),
            title=ft.Text(m["descricao"] or categoria),
            subtitle=ft.Text(f"{formatar_data(m['data'])}   {categoria}   {contas}"),
            trailing=ft.Row(
                [
                    ft.Text(valor, size=15, weight=ft.FontWeight.W_500, color=cor_valor),
                    ft.PopupMenuButton(
                        items=[
                            ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _: self.abrir_formulario(mov)),
                            ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _: self.excluir(m["id"])),
                        ]
                    ),
                ],
                tight=True,
            ),
            on_click=lambda _: self.abrir_formulario(mov),
        )

    def recarregar(self) -> None:
        contas = RepositorioContas(self.con).listar()
        self.filtro_conta.options = [ft.DropdownOption(key=TODAS, text="Todas")] + [
            ft.DropdownOption(key=c.id, text=c.nome) for c in contas
        ]
        if self.filtro_conta.value not in {o.key for o in self.filtro_conta.options}:
            self.filtro_conta.value = TODAS
        conta_id = None if self.filtro_conta.value == TODAS else self.filtro_conta.value

        movs = self.repo.listar_mes(self.seletor.ano, self.seletor.mes, conta_id)
        receitas = sum(m["valor"] for m in movs if m["tipo"] == "receita")
        despesas = sum(m["valor"] for m in movs if m["tipo"] == "despesa")
        self.totais.value = (
            f"{len(movs)} lancamentos   Receitas {formatar(receitas)}   Despesas {formatar(despesas)}"
        )
        self.lista.controls = [self.item(m) for m in movs] or [
            vazio("Nenhum lancamento neste mes", "Use o botao Nova para registrar um gasto ou uma entrada.")
        ]
