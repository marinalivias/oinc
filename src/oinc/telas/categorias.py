import sqlite3

import flet as ft

from oinc.telas.tema import FONTE_SEMI

from oinc.erros import ErroValidacao
from oinc.modelos import Categoria
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.telas.componentes import CORES, ICONES, avisar, bolinha, confirmar, icone, titulo

NENHUMA = "nenhuma"


class TelaCategorias(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, spacing=16)
        self._page = page
        self.con = con
        self.repo = RepositorioCategorias(con)
        self.tipo = ft.SegmentedButton(
            segments=[
                ft.Segment("despesa", label=ft.Text("Despesas")),
                ft.Segment("receita", label=ft.Text("Receitas")),
            ],
            selected=["despesa"],
            on_change=lambda _: self.recarregar(),
        )
        self.lista = ft.ListView(expand=True, spacing=0)
        self.controls = [
            ft.Row(
                [
                    titulo("Categorias"),
                    ft.FilledButton("Nova categoria", icon=ft.Icons.ADD, on_click=lambda _: self.abrir_formulario()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            self.tipo,
            self.lista,
        ]

    def tipo_atual(self) -> str:
        return self.tipo.selected[0]

    def abrir_formulario(self, categoria: Categoria | None = None, pai_id: str | None = None) -> None:
        tipo = categoria.tipo if categoria else self.tipo_atual()
        nome = ft.TextField(label="Nome", value=categoria.nome if categoria else "", autofocus=True)
        raizes = [c for c in self.repo.listar_por_tipo(tipo) if c.pai_id is None and (not categoria or c.id != categoria.id)]
        pai = ft.Dropdown(
            label="Dentro de",
            options=[ft.DropdownOption(key=NENHUMA, text="Nenhuma (categoria principal)")]
            + [ft.DropdownOption(key=c.id, text=c.nome) for c in raizes],
            value=(categoria.pai_id if categoria else pai_id) or NENHUMA,
            expand=True,
        )
        cor_inicial = categoria.cor if categoria else "#A8A0A6"
        if pai_id and not categoria:
            cor_inicial = self.repo.obter(pai_id).cor
        opcoes_cor = dict(CORES)
        opcoes_cor.setdefault(cor_inicial, cor_inicial)
        icone_inicial = categoria.icone if categoria else "sell_rounded"
        if pai_id and not categoria:
            icone_inicial = self.repo.obter(pai_id).icone
        simbolo = ft.Dropdown(
            label="Ícone",
            options=[
                ft.DropdownOption(key=chave, text=rotulo, leading_icon=ft.Icon(icone(chave)))
                for chave, rotulo in ICONES.items()
            ],
            value=icone_inicial if icone_inicial in ICONES else "sell_rounded",
            menu_height=320,
            expand=True,
        )
        cor = ft.Dropdown(
            label="Cor",
            options=[
                ft.DropdownOption(
                    key=hexa,
                    text=nome_cor,
                    leading_icon=ft.Icon(ft.Icons.CIRCLE, color=hexa),
                )
                for hexa, nome_cor in opcoes_cor.items()
            ],
            value=cor_inicial,
            expand=True,
        )

        def salvar(_):
            nova = Categoria(
                nome=nome.value,
                tipo=tipo,
                pai_id=None if pai.value == NENHUMA else pai.value,
                cor=cor.value,
                icone=simbolo.value,
            )
            if categoria:
                nova.id = categoria.id
            try:
                self.repo.salvar(nova)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self._page.pop_dialog()
            self.recarregar()

        self._page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Editar categoria" if categoria else "Nova categoria"),
                content=ft.Container(
                    ft.Column([nome, ft.Row([pai]), ft.Row([simbolo, cor])], tight=True, spacing=14), width=460
                ),
                actions=[
                    ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                    ft.FilledButton("Salvar", on_click=salvar),
                ],
            )
        )

    def excluir(self, categoria: Categoria) -> None:
        def executar():
            try:
                self.repo.excluir(categoria.id)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self.recarregar()

        confirmar(
            self._page,
            "Excluir categoria",
            f"Deseja excluir a categoria {categoria.nome}? Os lançamentos antigos continuam com ela.",
            executar,
        )

    def item(self, categoria: Categoria, filha: bool = False) -> ft.ListTile:
        acoes = [
            ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _: self.abrir_formulario(categoria)),
            ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _: self.excluir(categoria)),
        ]
        if not filha:
            acoes.insert(
                0,
                ft.PopupMenuItem(
                    content="Nova subcategoria",
                    icon=ft.Icons.ADD,
                    on_click=lambda _: self.abrir_formulario(pai_id=categoria.id),
                ),
            )
        return ft.ListTile(
            leading=bolinha(categoria.icone, categoria.cor, 30 if filha else 38),
            title=ft.Text(categoria.nome, font_family=None if filha else FONTE_SEMI),
            content_padding=ft.Padding.only(left=48 if filha else 16, right=8),
            dense=filha,
            trailing=ft.PopupMenuButton(items=acoes),
            on_click=lambda _: self.abrir_formulario(categoria),
        )

    def recarregar(self) -> None:
        controles = []
        for pai, filhas in self.repo.em_arvore(self.tipo_atual()):
            controles.append(self.item(pai))
            controles += [self.item(f, filha=True) for f in filhas]
        self.lista.controls = controles or [ft.Container(ft.Text("Nenhuma categoria"), padding=16)]
