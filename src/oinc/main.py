import os
from pathlib import Path

import flet as ft

from oinc import preferencias
from oinc.db.conexao import conectar
from oinc.telas.categorias import TelaCategorias
from oinc.telas.contas import TelaContas
from oinc.telas.inicio import TelaInicio
from oinc.telas.movimentacoes import TelaMovimentacoes
from oinc.telas.tema import tema_claro, tema_escuro

ASSETS = str(Path(__file__).resolve().parent / "assets")

DESTINOS = [
    ("Inicio", ft.Icons.HOME_OUTLINED, ft.Icons.HOME_ROUNDED),
    ("Lancamentos", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG_ROUNDED),
    ("Contas", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, ft.Icons.ACCOUNT_BALANCE_WALLET_ROUNDED),
    ("Categorias", ft.Icons.SELL_OUTLINED, ft.Icons.SELL_ROUNDED),
]

MODOS = {"claro": ft.ThemeMode.LIGHT, "escuro": ft.ThemeMode.DARK}


def main(page: ft.Page):
    page.title = "Oinc"
    page.theme = tema_claro()
    page.dark_theme = tema_escuro()
    page.theme_mode = MODOS.get(preferencias.ler().get("tema"), ft.ThemeMode.SYSTEM)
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

    def escuro() -> bool:
        if page.theme_mode == ft.ThemeMode.SYSTEM:
            return page.platform_brightness == ft.Brightness.DARK
        return page.theme_mode == ft.ThemeMode.DARK

    botao_tema = ft.IconButton(tooltip="Alternar modo claro e escuro")

    def icone_tema() -> None:
        botao_tema.icon = ft.Icons.LIGHT_MODE_OUTLINED if escuro() else ft.Icons.DARK_MODE_OUTLINED

    def alternar_tema(_) -> None:
        novo = "claro" if escuro() else "escuro"
        page.theme_mode = MODOS[novo]
        preferencias.salvar("tema", novo)
        icone_tema()
        page.update()

    botao_tema.on_click = alternar_tema
    icone_tema()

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
                            ft.NavigationRailDestination(
                                icon=i, selected_icon=ft.Icon(s, color=ft.Colors.SURFACE), label=n
                            )
                            for n, i, s in DESTINOS
                        ],
                        selected_index=0,
                        bgcolor=ft.Colors.SURFACE,
                        indicator_color=ft.Colors.ON_SURFACE,
                        trailing=ft.Container(botao_tema, padding=ft.Padding.only(top=24)),
                        leading=ft.Container(
                            ft.Image(src="mascote.svg", width=56, height=56),
                            padding=ft.Padding.only(top=12, bottom=16),
                        ),
                        label_type=ft.NavigationRailLabelType.ALL,
                        min_width=96,
                        on_change=lambda e: mostrar(e.control.selected_index),
                    ),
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
