import os
from pathlib import Path

import flet as ft

from oinc.db.conexao import conectar
from oinc.telas.categorias import TelaCategorias
from oinc.telas.contas import TelaContas
from oinc.telas.inicio import TelaInicio
from oinc.telas.movimentacoes import TelaMovimentacoes
from oinc.telas.tema import tema_claro, tema_escuro

ASSETS = str(Path(__file__).resolve().parent / "assets")

DESTINOS = [
    ("Inicio", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD),
    ("Movimentacoes", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG),
    ("Contas", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, ft.Icons.ACCOUNT_BALANCE_WALLET),
    ("Categorias", ft.Icons.CATEGORY_OUTLINED, ft.Icons.CATEGORY),
]


def main(page: ft.Page):
    page.title = "Oinc"
    page.theme = tema_claro()
    page.dark_theme = tema_escuro()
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
                        leading=ft.Container(
                            ft.Image(src="mascote.svg", width=56, height=56),
                            padding=ft.Padding.only(top=12, bottom=16),
                        ),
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
    if os.getenv("OINC_WEB"):
        ft.run(main, view=ft.AppView.WEB_BROWSER, port=int(os.getenv("OINC_PORTA", "8550")), assets_dir=ASSETS)
    else:
        ft.run(main, assets_dir=ASSETS)


if __name__ == "__main__":
    executar()
