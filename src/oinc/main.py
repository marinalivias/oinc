import asyncio
import os
import time
from pathlib import Path

import flet as ft

from oinc import preferencias
from oinc.db.conexao import conectar
from oinc.telas.cartoes import TelaCartoes
from oinc.telas.categorias import TelaCategorias
from oinc.telas.cofrinhos import TelaCofrinhos
from oinc.telas.contas import TelaContas
from oinc.telas.graficos import TelaGraficos
from oinc.telas.inicio import TelaInicio
from oinc.telas.movimentacoes import TelaMovimentacoes
from oinc.telas.planejamento import TelaPlanejamento
from oinc.telas.tema import FONTE_BLACK, FONTES, tema_claro, tema_escuro

ASSETS = str(Path(__file__).resolve().parent / "assets")

DESTINOS = [
    ("Início", ft.Icons.HOME_OUTLINED, ft.Icons.HOME_ROUNDED),
    ("Lançamentos", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG_ROUNDED),
    ("Cartões", ft.Icons.CREDIT_CARD_OUTLINED, ft.Icons.CREDIT_CARD_ROUNDED),
    ("Planejamento", ft.Icons.EVENT_NOTE_OUTLINED, ft.Icons.EVENT_NOTE_ROUNDED),
    ("Gráficos", ft.Icons.DONUT_LARGE_OUTLINED, ft.Icons.DONUT_LARGE_ROUNDED),
    ("Cofrinhos", ft.Icons.SAVINGS_OUTLINED, ft.Icons.SAVINGS_ROUNDED),
    ("Contas", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, ft.Icons.ACCOUNT_BALANCE_WALLET_ROUNDED),
    ("Categorias", ft.Icons.SELL_OUTLINED, ft.Icons.SELL_ROUNDED),
]

DURACAO = int(os.getenv("OINC_DURACAO", "380"))

MODOS = {"claro": ft.ThemeMode.LIGHT, "escuro": ft.ThemeMode.DARK}


def main(page: ft.Page):
    page.title = "Oinc"
    if not page.web:
        page.window.icon = str(Path(ASSETS) / "icon.png")
        page.window.min_width = 900
        page.window.min_height = 600
    page.fonts = FONTES
    page.theme = tema_claro()
    page.dark_theme = tema_escuro()
    page.theme_mode = MODOS.get(preferencias.ler().get("tema"), ft.ThemeMode.SYSTEM)
    page.padding = 0

    logo = ft.Container(
        ft.Column(
            [
                ft.Image(src="icone.svg", width=112, height=112),
                ft.Text("oinc", size=44, font_family=FONTE_BLACK, color=ft.Colors.PRIMARY),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=0,
        ),
        scale=0.82,
        opacity=0,
        animate_scale=ft.Animation(520, ft.AnimationCurve.EASE_OUT_BACK),
        animate_opacity=ft.Animation(320, ft.AnimationCurve.EASE_OUT),
    )
    barra = ft.Container(
        ft.ProgressBar(width=120, bar_height=4, color=ft.Colors.PRIMARY, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, border_radius=4),
        opacity=0,
        animate_opacity=ft.Animation(400, ft.AnimationCurve.EASE_OUT),
        padding=ft.Padding.only(top=18),
    )
    carregando = ft.Container(
        ft.Column([logo, barra], horizontal_alignment=ft.CrossAxisAlignment.CENTER, alignment=ft.MainAxisAlignment.CENTER, spacing=0),
        alignment=ft.Alignment.CENTER,
        expand=True,
        bgcolor=ft.Colors.SURFACE,
    )
    raiz = ft.AnimatedSwitcher(
        carregando,
        transition=ft.AnimatedSwitcherTransition.FADE,
        duration=380,
        switch_in_curve=ft.AnimationCurve.EASE_OUT,
        expand=True,
    )
    page.add(raiz)
    page.update()
    if not page.web:
        page.window.visible = True
        page.update()
    time.sleep(0.05)
    logo.scale = 1
    logo.opacity = 1
    barra.opacity = 1
    page.update()
    inicio_carga = time.monotonic()

    con = conectar()
    nomes = [n for n, _, _ in DESTINOS]

    def ir_para(nome: str) -> None:
        indice = nomes.index(nome)
        for navegacao in (trilho, page.navigation_bar):
            if navegacao is not None:
                navegacao.selected_index = indice
        mostrar(indice)

    def abrir_mes(ano: int, mes: int) -> None:
        inicio.seletor.definir(ano, mes)
        ir_para("Início")

    def abrir_lancamentos(conta_id: str) -> None:
        lancamentos.filtro_conta.value = conta_id
        lancamentos.busca.value = ""
        ir_para("Lançamentos")

    inicio = TelaInicio(page, con, ir_para)
    lancamentos = TelaMovimentacoes(page, con)
    telas = [
        inicio,
        lancamentos,
        TelaCartoes(page, con),
        TelaPlanejamento(page, con),
        TelaGraficos(page, con, abrir_mes),
        TelaCofrinhos(page, con),
        TelaContas(page, con, abrir_lancamentos, ir_para),
        TelaCategorias(page, con),
    ]
    trilho = None
    troca = ft.AnimatedSwitcher(
        ft.Container(),
        transition=ft.AnimatedSwitcherTransition.FADE,
        duration=DURACAO,
        reverse_duration=DURACAO // 3,
        switch_in_curve=ft.AnimationCurve.EASE_OUT_CUBIC,
        switch_out_curve=ft.AnimationCurve.EASE_IN,
        expand=True,
    )
    area = ft.Container(troca, expand=True, padding=ft.Padding.only(left=20, right=24, top=18, bottom=16))
    trocas = {"n": 0}

    def blocos(tela) -> list:
        return [c for c in getattr(tela, "controls", [])[:12] if c.visible is not False]

    def preparar_cascata(tela) -> list:
        filhos = blocos(tela)
        for filho in filhos:
            filho.animate_opacity = ft.Animation(int(DURACAO * 1.1), ft.AnimationCurve.EASE_OUT)
            filho.animate_offset = ft.Animation(int(DURACAO * 1.4), ft.AnimationCurve.EASE_OUT_CUBIC)
            filho.opacity = 0
            filho.offset = ft.Offset(0, 0.12)
        return filhos

    async def cascata(conteudo: ft.Container, filhos: list) -> None:
        await asyncio.sleep(0.03)
        conteudo.offset = ft.Offset(0, 0)
        conteudo.update()
        for filho in filhos:
            filho.opacity = 1
            filho.offset = ft.Offset(0, 0)
            filho.update()
            await asyncio.sleep(DURACAO / 1000 / 7)

    def mostrar(indice: int) -> None:
        tela = telas[indice]
        tela.recarregar()
        trocas["n"] += 1
        filhos = preparar_cascata(tela)
        conteudo = ft.Container(
            tela,
            expand=True,
            key=f"tela-{indice}-{trocas['n']}",
            offset=ft.Offset(0, 0.02),
            animate_offset=ft.Animation(int(DURACAO * 1.2), ft.AnimationCurve.EASE_OUT_CUBIC),
        )
        troca.content = conteudo
        page.update()
        page.run_task(cascata, conteudo, filhos)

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
        layout = ft.SafeArea(area, expand=True)
    else:
        trilho = ft.NavigationRail(
            destinations=[
                ft.NavigationRailDestination(icon=i, selected_icon=ft.Icon(s, color=ft.Colors.SURFACE), label=n)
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
            scrollable=True,
        )
        layout = ft.Row([trilho, area], expand=True, spacing=0)
    telas[0].recarregar()
    filhos_iniciais = preparar_cascata(telas[0])
    conteudo_inicial = ft.Container(telas[0], expand=True, key="tela-0")
    troca.content = conteudo_inicial
    time.sleep(max(0.0, 0.7 - (time.monotonic() - inicio_carga)))
    raiz.content = layout
    page.update()
    page.run_task(cascata, conteudo_inicial, filhos_iniciais)


def executar():
    if os.getenv("OINC_WEB"):
        ft.run(main, view=ft.AppView.WEB_BROWSER, port=int(os.getenv("OINC_PORTA", "8550")), assets_dir=ASSETS)
    else:
        ft.run(main, view=ft.AppView.FLET_APP_HIDDEN, assets_dir=ASSETS)


if __name__ == "__main__":
    executar()
