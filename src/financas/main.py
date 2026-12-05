import os

import flet as ft

from financas.db.conexao import conectar
from financas.telas.categorias import TelaCategorias
from financas.telas.contas import TelaContas
from financas.telas.inicio import TelaInicio
from financas.telas.movimentacoes import TelaMovimentacoes

DESTINOS = [
    ("Inicio", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD),
    ("Movimentacoes", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG),
    ("Contas", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, ft.Icons.ACCOUNT_BALANCE_WALLET),
    ("Categorias", ft.Icons.CATEGORY_OUTLINED, ft.Icons.CATEGORY),
]


def main(page: ft.Page):
    page.title = "Financas"
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.TEAL)
    page.dark_theme = ft.Theme(color_scheme_seed=ft.Colors.TEAL)
    page.theme_mode = ft.ThemeMode.SYSTEM
    page.padding = 0

    con = conectar()
    telas = [
        TelaInicio(page, con),
        TelaMovimentacoes(page, con),
        TelaContas(page, con),
        TelaCategorias(page, con),
    ]
    area = ft.Container(expand=True, padding=ft.Padding.symmetric(horizontal=20, vertical=16))

    def mostrar(indice: int) -> None:
        tela = telas[indice]
        tela.recarregar()
        area.content = tela
        page.update()

    celular = page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS)
    if celular:
        page.navigation_bar = ft.NavigationBar(
            destinations=[ft.NavigationBarDestination(icon=i, selected_icon=s, label=n) for n, i, s in DESTINOS],
            selected_index=0,
            on_change=lambda e: mostrar(e.control.selected_index),
        )
        page.add(ft.SafeArea(area, expand=True))
    else:
        page.add(
            ft.Row(
                [
                    ft.NavigationRail(
                        destinations=[
                            ft.NavigationRailDestination(icon=i, selected_icon=s, label=n) for n, i, s in DESTINOS
                        ],
                        selected_index=0,
                        label_type=ft.NavigationRailLabelType.ALL,
                        min_width=96,
                        on_change=lambda e: mostrar(e.control.selected_index),
                    ),
                    ft.VerticalDivider(width=1),
                    area,
                ],
                expand=True,
                spacing=0,
            )
        )
    mostrar(0)


def executar():
    if os.getenv("FINANCAS_WEB"):
        ft.run(main, view=ft.AppView.WEB_BROWSER, port=int(os.getenv("FINANCAS_PORTA", "8550")))
    else:
        ft.run(main)


if __name__ == "__main__":
    executar()
