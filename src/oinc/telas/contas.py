import sqlite3

import flet as ft

from oinc.telas.tema import FONTE_SEMI

from oinc.erros import ErroValidacao
from oinc.modelos import TIPOS_CONTA, Conta
from oinc.repositorios.contas import RepositorioContas
from oinc.servicos.saldo import amanha, saldos_por_conta
from oinc.telas.componentes import COR_DESPESA, avisar, confirmar, titulo, vazio
from oinc.util import formatar, para_centavos

ICONES_CONTA = {
    "corrente": ft.Icons.ACCOUNT_BALANCE,
    "poupanca": ft.Icons.SAVINGS,
    "dinheiro": ft.Icons.PAYMENTS,
    "cartao": ft.Icons.CREDIT_CARD,
    "investimento": ft.Icons.TRENDING_UP,
}


class TelaContas(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, spacing=16)
        self._page = page
        self.con = con
        self.repo = RepositorioContas(con)
        self.lista = ft.ListView(expand=True, spacing=2)
        self.controls = [
            ft.Row(
                [
                    titulo("Contas"),
                    ft.FilledButton("Nova conta", icon=ft.Icons.ADD, on_click=lambda _: self.abrir_formulario()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.Container(
                ft.Row(
                    [
                        ft.Icon(ft.Icons.LIGHTBULB_ROUNDED, color=ft.Colors.ON_PRIMARY_CONTAINER),
                        ft.Text(
                            "Contas são os lugares onde o seu dinheiro fica: a carteira, o banco, a poupança. "
                            "Se você usa um lugar só, deixe só uma conta (pode renomear a Carteira para o nome do seu banco) "
                            "e o app nem pergunta a conta nos lançamentos. Se usa mais de um, cada lançamento diz de onde o dinheiro saiu "
                            "e aqui você vê quanto tem em cada lugar.\n"
                            "Saldo inicial é quanto a conta tinha quando você começou a usar o app.",
                            color=ft.Colors.ON_PRIMARY_CONTAINER,
                            expand=True,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    spacing=12,
                ),
                bgcolor=ft.Colors.PRIMARY_CONTAINER,
                border_radius=18,
                padding=16,
            ),
            self.lista,
        ]

    def abrir_formulario(self, conta: Conta | None = None) -> None:
        nome = ft.TextField(label="Nome", value=conta.nome if conta else "", autofocus=True)
        tipo = ft.Dropdown(
            label="Tipo",
            options=[ft.DropdownOption(key=k, text=v) for k, v in TIPOS_CONTA.items()],
            value=conta.tipo if conta else "corrente",
            expand=True,
        )
        saldo = ft.TextField(
            label="Saldo inicial",
            prefix=ft.Text("R$ "),
            value=formatar(conta.saldo_inicial).replace("R$ ", "") if conta else "0,00",
        )

        def salvar(_):
            try:
                valor = para_centavos(saldo.value)
            except ValueError:
                saldo.error = "Valor inválido"
                dialogo.update()
                return
            nova = Conta(nome=nome.value, tipo=tipo.value, saldo_inicial=valor)
            if conta:
                nova.id = conta.id
            try:
                self.repo.salvar(nova)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self._page.pop_dialog()
            self.recarregar()
            self.update()

        dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar conta" if conta else "Nova conta"),
            content=ft.Container(ft.Column([nome, ft.Row([tipo]), saldo], tight=True, spacing=14), width=400),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                ft.FilledButton("Salvar", on_click=salvar),
            ],
        )
        self._page.show_dialog(dialogo)

    def excluir(self, conta: Conta) -> None:
        def executar():
            try:
                self.repo.excluir(conta.id)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self.recarregar()
            self.update()

        confirmar(self._page, "Excluir conta", f"Deseja excluir a conta {conta.nome}?", executar)

    def item(self, conta: Conta, saldo: int) -> ft.ListTile:
        return ft.ListTile(
            leading=ft.Icon(ICONES_CONTA[conta.tipo]),
            title=ft.Text(conta.nome),
            subtitle=ft.Text(f"{TIPOS_CONTA[conta.tipo]}   Saldo inicial {formatar(conta.saldo_inicial)}"),
            trailing=ft.Row(
                [
                    ft.Text(formatar(saldo), size=15, font_family=FONTE_SEMI, color=COR_DESPESA if saldo < 0 else None),
                    ft.PopupMenuButton(
                        items=[
                            ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _: self.abrir_formulario(conta)),
                            ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _: self.excluir(conta)),
                        ]
                    ),
                ],
                tight=True,
            ),
            on_click=lambda _: self.abrir_formulario(conta),
        )

    def recarregar(self) -> None:
        saldos = saldos_por_conta(self.con, ate=amanha())
        self.lista.controls = [self.item(c, saldos.get(c.id, 0)) for c in self.repo.listar()] or [
            vazio("Nenhuma conta cadastrada", "Crie uma conta para começar a registrar.")
        ]
