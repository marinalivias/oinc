import asyncio
import math
import os
import time
from datetime import date
from pathlib import Path

import flet as ft

from oinc import preferencias
from oinc.db.conexao import conectar
from oinc.telas.cartoes import TelaCartoes
from oinc.telas.categorias import TelaCategorias
from oinc.telas.cofrinhos import TelaCofrinhos
from oinc.telas.componentes import COMPACTO, avisar, botao_inicio, notificar
from oinc.telas.contas import TelaContas
from oinc.telas.graficos import TelaGraficos
from oinc.telas.inicio import TelaInicio
from oinc.telas.movimentacoes import TelaMovimentacoes
from oinc.telas.mais import TelaMais
from oinc.telas.planejamento import TelaPlanejamento
from oinc.telas.troca import TelaDados
from oinc.telas.tema import FONTE_SEMI, FONTES, FUNDO_CLARO, FUNDO_ESCURO, tema_claro, tema_escuro

ASSETS = str(Path(__file__).resolve().parent.parent / "assets")

DESTINOS = [
    ("Início", ft.Icons.HOME_OUTLINED, ft.Icons.HOME_ROUNDED),
    ("Lançamentos", ft.Icons.RECEIPT_LONG_OUTLINED, ft.Icons.RECEIPT_LONG_ROUNDED),
    ("Cartões", ft.Icons.CREDIT_CARD_OUTLINED, ft.Icons.CREDIT_CARD_ROUNDED),
    ("Planejamento", ft.Icons.EVENT_NOTE_OUTLINED, ft.Icons.EVENT_NOTE_ROUNDED),
    ("Gráficos", ft.Icons.DONUT_LARGE_OUTLINED, ft.Icons.DONUT_LARGE_ROUNDED),
    ("Cofrinhos", ft.Icons.SAVINGS_OUTLINED, ft.Icons.SAVINGS_ROUNDED),
    ("Contas", ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, ft.Icons.ACCOUNT_BALANCE_WALLET_ROUNDED),
    ("Categorias", ft.Icons.SELL_OUTLINED, ft.Icons.SELL_ROUNDED),
    ("Dados", ft.Icons.LOCK_OUTLINE_ROUNDED, ft.Icons.LOCK_ROUNDED),
]

DURACAO = int(os.getenv("OINC_DURACAO", "260"))
FATOR = DURACAO / 260

DETALHES = [
    "Resumo do mês",
    "Tudo o que entrou e saiu",
    "Faturas e limite",
    "Previsão, contas fixas e simulações",
    "O ano mês a mês",
    "Metas e dinheiro guardado",
    "Saldo de cada conta",
    "Onde o dinheiro vai",
    "Exportar, importar extratos e boletos",
]

CURTOS = {"Lançamentos": "Extrato"}

MODOS = {"claro": ft.ThemeMode.LIGHT, "escuro": ft.ThemeMode.DARK}


async def main(page: ft.Page):
    page.title = "Oinc"
    celular = page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS) or bool(os.getenv("OINC_CELULAR"))
    COMPACTO["ativo"] = celular
    if not page.web and not celular:
        page.window.icon = str(Path(ASSETS) / "icon.png")
        page.window.min_width = 900
        page.window.min_height = 600
    page.fonts = FONTES
    page.theme = tema_claro(celular)
    page.dark_theme = tema_escuro(celular)
    page.theme_mode = MODOS.get(preferencias.ler().get("tema"), ft.ThemeMode.SYSTEM)
    page.padding = 0

    def ms(valor: float) -> int:
        return int(valor * FATOR)

    def anel(tamanho: int) -> ft.Container:
        return ft.Container(
            width=tamanho,
            height=tamanho,
            border_radius=tamanho,
            border=ft.Border.all(2.5, ft.Colors.with_opacity(0.55, ft.Colors.PRIMARY)),
            scale=0.12,
            opacity=0.9,
            animate_scale=ft.Animation(ms(1100), ft.AnimationCurve.EASE_OUT_CUBIC),
            animate_opacity=ft.Animation(ms(1100), ft.AnimationCurve.EASE_OUT),
        )

    aneis = [anel(260), anel(260), anel(260)]
    brilho = ft.Container(
        width=300,
        height=300,
        border_radius=300,
        bgcolor=ft.Colors.with_opacity(0.13, ft.Colors.PRIMARY),
        scale=0.2,
        opacity=0,
        animate_scale=ft.Animation(ms(700), ft.AnimationCurve.EASE_OUT_CUBIC),
        animate_opacity=ft.Animation(ms(500), ft.AnimationCurve.EASE_OUT),
    )
    porco = ft.Container(
        ft.Image(src="porco_sem_moeda.svg", width=150, height=150),
        scale=0.4,
        opacity=0,
        animate_scale=ft.Animation(ms(520), ft.AnimationCurve.EASE_OUT_BACK),
        animate_opacity=ft.Animation(ms(300), ft.AnimationCurve.EASE_OUT),
    )
    moeda = ft.Container(
        ft.Image(src="moeda.svg", width=30, height=30),
        left=60,
        top=24,
        offset=ft.Offset(0, -4),
        opacity=0,
        animate_offset=ft.Animation(ms(380), ft.AnimationCurve.EASE_IN_QUAD),
        animate_opacity=ft.Animation(ms(160), ft.AnimationCurve.EASE_OUT),
        animate_scale=ft.Animation(ms(160), ft.AnimationCurve.EASE_IN),
    )
    def centro(controle):
        return ft.Container(controle, alignment=ft.Alignment.CENTER, expand=True)

    carregando = ft.Container(
        ft.Stack(
            [centro(brilho)]
            + [centro(a) for a in aneis]
            + [
                centro(
                    ft.Stack([porco, moeda], width=150, height=150)
                )
            ],
            expand=True,
        ),
        bgcolor=ft.Colors.SURFACE,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        left=0,
        right=0,
        top=0,
        bottom=0,
        animate_opacity=ft.Animation(ms(380), ft.AnimationCurve.EASE_OUT),
    )
    raiz = ft.Stack([carregando], expand=True)
    page.add(raiz)
    page.update()
    if not page.web and not celular:
        page.window.visible = True
        page.update()

    async def tempo(segundos: float) -> None:
        await asyncio.sleep(segundos * FATOR)

    await tempo(0.05)
    brilho.scale, brilho.opacity = 1, 1
    porco.scale, porco.opacity = 1, 1
    page.update()
    await tempo(0.32)
    moeda.opacity = 1
    moeda.offset = ft.Offset(0, 0)
    page.update()
    await tempo(0.38)
    moeda.scale, moeda.opacity = 0.3, 0
    porco.animate_scale = ft.Animation(ms(140), ft.AnimationCurve.EASE_OUT)
    porco.scale = 1.12
    for i, a in enumerate(aneis):
        a.animate_scale = ft.Animation(ms(900 + i * 300), ft.AnimationCurve.EASE_OUT_CUBIC)
        a.animate_opacity = ft.Animation(ms(900 + i * 300), ft.AnimationCurve.EASE_IN)
        a.scale, a.opacity = 1.5 + i * 0.6, 0
    page.update()
    await tempo(0.14)
    porco.animate_scale = ft.Animation(ms(380), ft.AnimationCurve.ELASTIC_OUT)
    porco.scale = 1
    page.update()
    inicio_carga = time.monotonic()

    con = conectar()
    nomes = [n for n, _, _ in DESTINOS]

    def marcar_navegacao(indice: int) -> None:
        if trilho is not None and indice < len(DESTINOS):
            trilho.selected_index = indice
        if page.navigation_bar is not None:
            page.navigation_bar.selected_index = BARRA.index(indice) if indice in BARRA else len(BARRA) - 1

    def ir_para(nome: str, forcar: bool = False) -> None:
        indice = nomes.index(nome)
        marcar_navegacao(indice)
        mostrar(indice, forcar)

    def tema_atual() -> tuple[str, str]:
        return ("Modo claro", ft.Icons.LIGHT_MODE_ROUNDED) if escuro() else ("Modo escuro", ft.Icons.DARK_MODE_ROUNDED)

    def abrir_mes(ano: int, mes: int) -> None:
        inicio.seletor.definir(ano, mes)
        ir_para("Início", forcar=True)

    def abrir_lancamentos(conta_id: str) -> None:
        lancamentos.focar(conta_id=conta_id)
        ir_para("Lançamentos", forcar=True)

    def abrir_extrato(**filtros) -> None:
        lancamentos.focar(**filtros)
        ir_para("Lançamentos", forcar=True)

    def abrir_planejamento(aba: str) -> None:
        planejamento.abrir_aba(aba)
        ir_para("Planejamento", forcar=True)

    sistema_notificacoes = {"atual": None}

    def abrir_notificacoes() -> None:
        sistema = sistema_notificacoes["atual"]
        if sistema is None:
            avisar(page, "As notificações do sistema só funcionam no app instalado no celular.", erro=True, titulo_aviso="Só no celular")
            return
        page.run_task(sistema.abrir_painel)

    def abrir_fatura(cartao_id: str, ano: int, mes: int) -> None:
        cartoes.cartao_id, cartoes.ano, cartoes.mes = cartao_id, ano, mes
        ir_para("Cartões", forcar=True)

    inicio = TelaInicio(page, con, ir_para, abrir_extrato, abrir_planejamento, abrir_fatura)
    lancamentos = TelaMovimentacoes(page, con)
    planejamento = TelaPlanejamento(page, con, abrir_extrato)
    cartoes = TelaCartoes(page, con)
    telas = [
        inicio,
        lancamentos,
        cartoes,
        planejamento,
        TelaGraficos(page, con, abrir_mes),
        TelaCofrinhos(page, con),
        TelaContas(page, con, abrir_lancamentos, ir_para),
        TelaCategorias(page, con),
        TelaDados(page, con, page.update),
    ]
    MAIS = len(telas)
    BARRA = [0, 1, 2, 5, MAIS]
    telas.append(
        TelaMais(
            [(DESTINOS[i][2], DESTINOS[i][0], DETALHES[i], lambda i=i: ir_para(DESTINOS[i][0])) for i in range(len(DESTINOS)) if i not in BARRA]
            + [
                (lambda: tema_atual()[1], lambda: tema_atual()[0], "Troca as cores do app", lambda: alternar_tema(None)),
            ]
            + ([(ft.Icons.NOTIFICATIONS_ROUNDED, "Notificações", "Lembretes no painel do celular", lambda: abrir_notificacoes())] if celular else [])
        )
    )
    trilho = None
    ESCONDIDA = ft.Offset(0, 0.025)

    def camada(indice: int, tela) -> ft.Container:
        tela.scroll = None
        tela.expand = False
        conteudo = tela if indice == 0 else ft.Column([botao_inicio(lambda: ir_para("Início")), tela], spacing=0)
        return ft.Container(
            ft.Column([ft.Container(conteudo, padding=ft.Padding.symmetric(horizontal=12, vertical=10))], scroll=ft.ScrollMode.AUTO, expand=True),
            left=0,
            right=0,
            top=0,
            bottom=0,
            offset=ESCONDIDA,
            opacity=0.0,
            ignore_interactions=True,
            animate_offset=ft.Animation(int(DURACAO * 1.2), ft.AnimationCurve.EASE_OUT_CUBIC),
            animate_opacity=ft.Animation(DURACAO, ft.AnimationCurve.EASE_OUT),
        )

    camadas = [camada(i, t) for i, t in enumerate(telas)]
    pilha = ft.Stack(camadas, expand=True)
    margem = ft.Padding.all(0) if celular else ft.Padding.only(left=8, right=12, top=8, bottom=6)
    area = ft.Container(pilha, expand=True, padding=margem)
    versoes: dict[int, tuple] = {}
    atual = {"indice": None}

    def versao_dados() -> tuple:
        return (con.total_changes, date.today())

    def preparar(indice: int, forcar: bool = False) -> None:
        if forcar or versoes.get(indice) != versao_dados():
            telas[indice].recarregar()
            versoes[indice] = versao_dados()

    def exibir(indice: int) -> None:
        anterior = atual["indice"]
        if anterior is not None and anterior != indice:
            velha = camadas[anterior]
            velha.opacity, velha.offset, velha.ignore_interactions = 0.0, ESCONDIDA, True
        nova = camadas[indice]
        nova.opacity, nova.offset, nova.ignore_interactions = 1.0, ft.Offset(0, 0), False
        atual["indice"] = indice

    def mostrar(indice: int, forcar: bool = False) -> None:
        preparar(indice, forcar)
        exibir(indice)
        page.update()

    def escuro() -> bool:
        if page.theme_mode == ft.ThemeMode.SYSTEM:
            return page.platform_brightness == ft.Brightness.DARK
        return page.theme_mode == ft.ThemeMode.DARK

    simbolo_tema = ft.Icon(ft.Icons.DARK_MODE_ROUNDED, size=22)
    rotulo_tema = ft.Text(size=12, font_family=FONTE_SEMI, text_align=ft.TextAlign.CENTER)
    giro = ft.Container(
        simbolo_tema,
        rotate=ft.Rotate(0),
        animate_rotation=ft.Animation(ms(520), ft.AnimationCurve.EASE_OUT_BACK),
    )
    botao_tema = ft.Container(
        ft.Column([giro, rotulo_tema], spacing=4, tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        padding=ft.Padding.symmetric(vertical=8, horizontal=8),
        border_radius=14,
        ink=True,
    )

    def icone_tema() -> None:
        rotulo_tema.value, simbolo_tema.icon = tema_atual()

    async def desvelar(veu: ft.Container) -> None:
        await asyncio.sleep(0.04)
        veu.opacity = 0
        veu.update()
        await asyncio.sleep(0.6 * FATOR)
        if veu in raiz.controls:
            raiz.controls.remove(veu)
            page.update()

    def alternar_tema(_) -> None:
        antigo = FUNDO_ESCURO if escuro() else FUNDO_CLARO
        veu = ft.Container(
            bgcolor=antigo,
            opacity=0.92,
            left=0,
            right=0,
            top=0,
            bottom=0,
            ignore_interactions=True,
            animate_opacity=ft.Animation(ms(480), ft.AnimationCurve.EASE_IN_OUT),
        )
        raiz.controls.append(veu)
        novo = "claro" if escuro() else "escuro"
        page.theme_mode = MODOS[novo]
        preferencias.salvar("tema", novo)
        giro.rotate = ft.Rotate(giro.rotate.angle + math.pi)
        icone_tema()
        if atual["indice"] == MAIS:
            telas[MAIS].recarregar()
        page.update()
        page.run_task(desvelar, veu)

    botao_tema.on_click = alternar_tema
    icone_tema()

    if celular:
        page.navigation_bar = ft.NavigationBar(
            destinations=[
                ft.NavigationBarDestination(icon=DESTINOS[i][1], selected_icon=DESTINOS[i][2], label=CURTOS.get(DESTINOS[i][0], DESTINOS[i][0]))
                if i < len(DESTINOS)
                else ft.NavigationBarDestination(icon=ft.Icons.MENU_ROUNDED, selected_icon=ft.Icons.MENU_OPEN_ROUNDED, label="Mais")
                for i in BARRA
            ],
            selected_index=0,
            label_behavior=ft.NavigationBarLabelBehavior.ALWAYS_SHOW,
            on_change=lambda e: mostrar(BARRA[e.control.selected_index]),
        )
        layout = ft.SafeArea(area, avoid_intrusions_bottom=False, expand=True)
    else:
        trilho = ft.NavigationRail(
            destinations=[
                ft.NavigationRailDestination(icon=i, selected_icon=ft.Icon(s, color=ft.Colors.SURFACE), label=n)
                for n, i, s in DESTINOS
            ],
            selected_index=0,
            bgcolor=ft.Colors.SURFACE,
            indicator_color=ft.Colors.ON_SURFACE,
            trailing=ft.Container(
                botao_tema,
                padding=ft.Padding.only(top=16, bottom=12),
            ),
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
    preparar(0)
    await asyncio.sleep(max(0.0, 0.55 * FATOR - (time.monotonic() - inicio_carga)))
    raiz.controls.insert(0, ft.Container(layout, left=0, right=0, top=0, bottom=0))
    carregando.opacity = 0
    carregando.ignore_interactions = True
    page.update()
    await asyncio.sleep(0.03)
    exibir(0)
    page.update()
    inicio.alertar()
    def abrir_rota(_=None) -> None:
        if (page.route or "").rstrip("/").endswith("/novo"):
            page.route = "/"
            ir_para("Início")
            inicio.adicionar(None)
            page.update()

    page.on_route_change = abrir_rota
    abrir_rota()
    if celular and page.views:
        vista = page.views[0]

        async def voltar(_):
            if atual["indice"] not in (None, 0):
                ir_para("Início")
                await vista.confirm_pop(False)
            else:
                await vista.confirm_pop(True)

        vista.can_pop = False
        vista.on_confirm_pop = voltar
        page.update()
    if not page.web and page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS):
        def tocar(chave: str | None) -> None:
            aviso = next((a for a in inicio.avisos if a.chave == chave), None)
            if aviso:
                inicio.abrir_aviso(aviso, fechar=False)

        try:
            from oinc.telas.notificacoes_sistema import NotificacoesSistema

            sistema = NotificacoesSistema(page, con, tocar)
            sistema_notificacoes["atual"] = sistema
            page.on_app_lifecycle_state_change = sistema.ao_mudar_estado
            page.run_task(sistema.preparar)
        except Exception as erro:
            notificar(page, "Notificações indisponíveis", f"{type(erro).__name__}: {erro}"[:90], "urgente", segundos=8)
    await asyncio.sleep(0.5 * FATOR)
    raiz.controls.remove(carregando)
    page.update()

def executar():
    if os.getenv("OINC_WEB"):
        ft.run(main, view=ft.AppView.WEB_BROWSER, port=int(os.getenv("OINC_PORTA", "8550")), assets_dir=ASSETS)
    else:
        os.environ.setdefault("FLET_NO_IMPELLER", "1")
        ft.run(main, view=ft.AppView.FLET_APP_HIDDEN, assets_dir=ASSETS)


if __name__ == "__main__":
    executar()
