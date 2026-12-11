import calendar
import sqlite3
from datetime import date, datetime

import flet as ft
import flet_charts as fc

from oinc import preferencias

from oinc.erros import ErroValidacao
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.servicos.cartao import desmarcar_paga, divida, marcar_paga
from oinc.servicos.cartao import fatura as fatura_cartao
from oinc.servicos.painel import dicas, dicas_ano, humor, humor_ano
from oinc.servicos.saldo import (
    amanha,
    cofrinhos_no_saldo,
    evolucao_ano,
    evolucao_saldo,
    gastos_por_categoria_periodo,
    gastos_por_mes,
    resumo_mes,
    resumo_periodo,
    saldos_por_conta,
)
from oinc.telas.componentes import (
    janela_dialogo,
    compacto,
    caixa_viva,
    estilo_segmentos,
    notificar,
    segmento,
    SeletorPeriodo,
    linha_clicavel,
    linha_filtros,
    rosca,
    rosca_com_legenda,
    avisar,
    bolinha,
    cartao,
    estilo_tooltip,
    texto_destacado,
    tooltip_barras,
    tooltip_linhas,
    vazio,
)
from oinc.util import intervalo_mes, somar_meses
from oinc.servicos.avisos import avisos, lidos, marcar_lido
from oinc.telas.movimentacoes import BarraRapida, FormularioMovimentacao
from oinc.telas.tema import COR_DESPESA, COR_RECEITA, FONTE_BLACK, FONTE_BOLD, FONTE_SEMI, RAIO
from oinc.util import MESES, formatar, para_centavos

ALTURA_TOPO = 330
ALTURA_VALOR = 92
ALTURA_GRAFICOS = 380

DIAS_SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]

ESTILO_DICA = {
    "alerta": (ft.Icons.LIGHTBULB_ROUNDED, ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER),
    "conquista": (ft.Icons.EMOJI_EVENTS_ROUNDED, ft.Colors.SECONDARY_CONTAINER, ft.Colors.ON_SECONDARY_CONTAINER),
    "info": (ft.Icons.INSIGHTS_ROUNDED, ft.Colors.PRIMARY_CONTAINER, ft.Colors.ON_PRIMARY_CONTAINER),
}


def saudacao() -> str:
    hora = datetime.now().hour
    if hora < 12:
        return "Bom dia!"
    if hora < 18:
        return "Boa tarde!"
    return "Boa noite!"


def hoje_por_extenso() -> str:
    hoje = date.today()
    return f"{DIAS_SEMANA[hoje.weekday()]}, {hoje.day} de {MESES[hoje.month - 1].lower()}"


def subtitulo(texto: str) -> ft.Text:
    return ft.Text(texto, size=16, font_family=FONTE_BOLD)


def reais(centavos: int) -> float:
    return round(centavos / 100, 2)


class TelaInicio(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection, ir_para=None, abrir_extrato=None, abrir_planejamento=None, abrir_fatura=None):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=14)
        self._page = page
        self.con = con
        self.seletor = SeletorPeriodo(lambda *_: self.atualizar(), modos=("mes", "ano"))
        self.seletor.usar_modo(preferencias.ler().get("inicio_modo") or "mes")
        self.titulo_contas = subtitulo("Contas do mês")
        self.saudacao = ft.Text(size=28, font_family=FONTE_BLACK)
        self.data = ft.Text(color=ft.Colors.ON_SURFACE_VARIANT)
        self.linha_saldo = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.linha_valores = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.linha_graficos = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.ir_para = ir_para
        self.abrir_extrato = abrir_extrato
        self.abrir_planejamento = abrir_planejamento
        self.abrir_fatura = abrir_fatura
        self.linha_dicas = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.fixas = ft.Column(spacing=0)
        self.fixas_resumo = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.avisos = []
        self.anunciados: set[str] = set()
        self.iniciado = False
        self.sino = ft.IconButton(
            ft.Icons.NOTIFICATIONS_NONE_ROUNDED,
            tooltip="Avisos",
            on_click=lambda _: self.abrir_avisos(),
            badge=ft.Badge(label="0", label_visible=False),
        )
        self.controls = [
            ft.Row(
                [
                    ft.Column([self.saudacao, self.data], spacing=0),
                    ft.Row(
                        [
                            self.sino,
                            ft.FilledButton(
                                "Novo lançamento",
                                icon=ft.Icons.ADD_ROUNDED,
                                on_click=self.adicionar,
                                style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=20, vertical=16)),
                            ),
                        ],
                        spacing=8,
                        tight=True,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                wrap=compacto(),
                run_spacing=10,
            ),
            BarraRapida(page, con, self.atualizar),
            linha_filtros(self.seletor),
            self.linha_saldo,
            self.linha_valores,
            self.linha_graficos,
            self.linha_dicas,
        ]

    def adicionar(self, _):
        if not RepositorioContas(self.con).listar():
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        FormularioMovimentacao(self._page, self.con, self.atualizar).abrir()

    def por_ano(self) -> bool:
        return self.seletor.por_ano()

    def ir(self, nome: str) -> None:
        if self.ir_para:
            self.ir_para(nome)

    def planejar(self, aba: str) -> None:
        if self.abrir_planejamento:
            self.abrir_planejamento(aba)

    def extrato(self, **filtros) -> None:
        if not self.abrir_extrato:
            return
        if self.por_ano():
            hoje = date.today()
            ano, mes = (hoje.year, hoje.month) if self.seletor.ano == hoje.year else (self.seletor.ano, 12)
        else:
            ano, mes = self.seletor.ano, self.seletor.mes
        self.abrir_extrato(ano=ano, mes=mes, **filtros)

    def atualizar(self, *_) -> None:
        modo = "ano" if self.por_ano() else "mes"
        if preferencias.ler().get("inicio_modo", "mes") != modo:
            preferencias.salvar("inicio_modo", modo)
        self.recarregar()
        self._page.update()

    def nao_lidos(self) -> list:
        marcados = lidos()
        return [a for a in self.avisos if a.chave not in marcados]

    def atualizar_avisos(self, anunciar: bool = False) -> None:
        self.avisos = avisos(self.con)
        pendentes = self.nao_lidos()
        urgentes = any(a.urgente for a in pendentes)
        self.sino.icon = ft.Icons.NOTIFICATIONS_ACTIVE_ROUNDED if pendentes else ft.Icons.NOTIFICATIONS_NONE_ROUNDED
        self.sino.icon_color = COR_DESPESA if urgentes else None
        self.sino.badge.label = str(len(pendentes))
        self.sino.badge.label_visible = bool(pendentes)
        self.sino.badge.bgcolor = COR_DESPESA if urgentes else ft.Colors.PRIMARY
        if anunciar:
            novos = [a for a in pendentes if a.chave not in self.anunciados]
            self.anunciados |= {a.chave for a in self.avisos}
            self.anunciar(novos)

    def anunciar(self, novos: list) -> None:
        if compacto():
            return
        for aviso in novos[:3]:
            notificar(
                self._page,
                aviso.titulo,
                aviso.texto,
                "urgente" if aviso.urgente else "aviso",
                segundos=5,
                ao_clicar=lambda a=aviso: self.abrir_aviso(a, fechar=False),
            )
        if len(novos) > 3:
            notificar(self._page, f"Mais {len(novos) - 3} notificações", "Toque para ver todas", "aviso", segundos=5, ao_clicar=self.abrir_avisos)

    def abrir_aviso(self, aviso, fechar: bool = True) -> None:
        marcar_lido(aviso.chave, True, self.avisos)
        if fechar:
            self._page.pop_dialog()
        self.atualizar_avisos()
        if aviso.fatura and self.abrir_fatura:
            self.abrir_fatura(*aviso.fatura)
        elif aviso.aba and self.abrir_planejamento:
            self.abrir_planejamento(aviso.aba)
        else:
            self.ir(aviso.destino)

    def abrir_avisos(self) -> None:
        self.atualizar_avisos()
        filtro = ft.SegmentedButton(
            segments=[ft.Segment("nao_lidas", label=ft.Text("Não lidas", no_wrap=True)), ft.Segment("todas", label=ft.Text("Todas", no_wrap=True))],
            selected=["nao_lidas" if self.nao_lidos() else "todas"],
            show_selected_icon=False,
            style=estilo_segmentos(),
        )
        lista = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO)
        caixa = ft.Container(lista, height=300)
        todas_lidas = ft.TextButton("Marcar todas como lidas", icon=ft.Icons.DONE_ALL_ROUNDED)

        def item(aviso, lido: bool) -> ft.Control:
            fundo, cor = (ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER) if aviso.urgente else (ft.Colors.PRIMARY_CONTAINER, ft.Colors.ON_PRIMARY_CONTAINER)
            icone = ft.Icons.PRIORITY_HIGH_ROUNDED if aviso.urgente else ft.Icons.NOTIFICATIONS_ROUNDED
            return ft.Container(
                ft.Row(
                    [
                        ft.Container(ft.Icon(icone, size=18, color=cor), width=36, height=36, border_radius=12, bgcolor=fundo, alignment=ft.Alignment.CENTER),
                        ft.Column(
                            [
                                ft.Text(aviso.titulo, font_family=FONTE_SEMI if lido else FONTE_BOLD, color=ft.Colors.ON_SURFACE_VARIANT if lido else None, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                                ft.Text(aviso.texto, size=12, color=ft.Colors.ON_SURFACE_VARIANT, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                            ],
                            spacing=1,
                            tight=True,
                            expand=True,
                        ),
                        ft.IconButton(
                            ft.Icons.MARK_EMAIL_UNREAD_OUTLINED if lido else ft.Icons.MARK_EMAIL_READ_OUTLINED,
                            icon_size=20,
                            tooltip="Marcar como não lida" if lido else "Marcar como lida",
                            on_click=lambda _, a=aviso, l=lido: trocar(a, not l),
                        ),
                    ],
                    spacing=12,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                padding=ft.Padding.only(left=12, right=4, top=10, bottom=10),
                border_radius=RAIO - 4,
                bgcolor=ft.Colors.SURFACE_CONTAINER_LOW if not lido else None,
                border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                opacity=0.75 if lido else 1,
                on_click=lambda _, a=aviso: self.abrir_aviso(a),
                ink=True,
            )

        def montar() -> None:
            marcados = lidos()
            pendentes = [a for a in self.avisos if a.chave not in marcados]
            mostrar = pendentes if filtro.selected[0] == "nao_lidas" else self.avisos
            filtro.segments[0].label.value = f"Não lidas ({len(pendentes)})" if pendentes else "Não lidas"
            if mostrar:
                lista.controls = [item(a, a.chave in marcados) for a in mostrar]
            else:
                lista.controls = [
                    ft.Container(
                        ft.Column(
                            [
                                ft.Image(src="mascote_feliz.svg", width=80, height=80),
                                ft.Text("Nada novo por aqui." if self.avisos else "Tudo em dia.", color=ft.Colors.ON_SURFACE_VARIANT),
                            ],
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            tight=True,
                        ),
                        alignment=ft.Alignment.CENTER,
                        padding=ft.Padding.only(top=40),
                    )
                ]
            todas_lidas.disabled = not pendentes
            poucos = len(mostrar) <= 4
            caixa.height = None if poucos else 340
            lista.scroll = None if poucos else ft.ScrollMode.AUTO

        def atualizar() -> None:
            montar()
            self.atualizar_avisos()
            self._page.update()

        def trocar(aviso, lido: bool) -> None:
            marcar_lido(aviso.chave, lido, self.avisos)
            atualizar()

        def marcar_todas(_) -> None:
            for aviso in self.avisos:
                marcar_lido(aviso.chave, True, self.avisos)
            atualizar()

        filtro.on_change = lambda _: atualizar()
        todas_lidas.on_click = marcar_todas
        montar()
        self._page.show_dialog(
            janela_dialogo(
                modal=True,
                title=ft.Text("Notificações"),
                content=ft.Container(ft.Column([ft.Row([filtro]), caixa], spacing=14, tight=True), width=460),
                actions=[todas_lidas, ft.FilledButton("Fechar", on_click=lambda _: self._page.pop_dialog())],
            )
        )

    def alertar(self) -> None:
        self.iniciado = True
        self.atualizar_avisos(anunciar=True)
        self._page.update()

    def recarregar(self) -> None:
        self.atualizar_avisos(anunciar=self.iniciado)
        self.saudacao.value = saudacao()
        self.data.value = hoje_por_extenso()
        if self.por_ano():
            self.recarregar_ano()
        else:
            self.recarregar_mes()

    def recarregar_mes(self) -> None:
        ano, mes = self.seletor.ano, self.seletor.mes
        hoje = date.today()
        dias_no_mes = calendar.monthrange(ano, mes)[1]
        if (ano, mes) == (hoje.year, hoje.month):
            ate_dia = hoje.day
        elif (ano, mes) < (hoje.year, hoje.month):
            ate_dia = dias_no_mes
        else:
            ate_dia = 1
        resumo = resumo_mes(self.con, ano, mes)
        inicio, fim = intervalo_mes(ano, mes)
        ant = intervalo_mes(*somar_meses(ano, mes, -1))
        nome_ant = MESES[somar_meses(ano, mes, -1)[1] - 1].lower()

        pontos = evolucao_saldo(self.con, ano, mes, ate_dia)
        atual_mes = (ano, mes) == (hoje.year, hoje.month)
        self.linha_saldo.controls = [
            self.cartao_saldo(
                pontos,
                "no mês",
                lambda x: f"{x}/{mes:02d}" if x else "Início do mês",
                f"Início de {MESES[mes - 1].lower()}",
                "hoje" if atual_mes else f"{ate_dia} {MESES[mes - 1][:3].lower()}",
            ),
            self.cartao_humor(humor(self.con, ano, mes), resumo),
        ]
        self.linha_valores.controls = self.cartoes_valores(resumo, self.terceiro_mes(ano, mes, resumo))
        self.preencher_fixas(ano, mes)
        self.titulo_contas.value = "Contas do mês"
        self.linha_graficos.controls = [
            self.cartao_categorias(inicio, fim, ant, nome_ant, resumo.despesas, f"Nenhum gasto em {MESES[mes - 1].lower()}"),
            cartao(
                ft.Column(
                    [
                        ft.Row(
                            [
                                self.titulo_contas,
                                ft.TextButton(
                                    "Gerenciar",
                                    icon=ft.Icons.TUNE_ROUNDED,
                                    on_click=lambda _: self.planejar("fixas"),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        self.fixas_resumo,
                        self.fixas,
                    ],
                    spacing=8,
                    scroll=None if compacto() else ft.ScrollMode.AUTO,
                ),
                height=None if compacto() else ALTURA_GRAFICOS,
                col={"md": 6},
            ),
        ]
        self.linha_dicas.controls = [ft.Container(self.cartao_dica(d), col={"md": 6}) for d in dicas(self.con, ano, mes)[:2]]

    def recarregar_ano(self) -> None:
        ano = self.seletor.ano
        hoje = date.today()
        inicio, fim = f"{ano}-01-01", f"{ano + 1}-01-01"
        resumo = resumo_periodo(self.con, inicio, fim)
        ate_mes = hoje.month if ano == hoje.year else (12 if ano < hoje.year else 0)
        pontos = evolucao_ano(self.con, ano, ate_mes)
        self.linha_saldo.controls = [
            self.cartao_saldo(
                pontos,
                "no ano",
                lambda x: f"Fim de {MESES[x - 1].lower()}" if x else f"Início de {ano}",
                f"Início de {ano}",
                "hoje" if ano == hoje.year else f"Fim de {ano}",
            ),
            self.cartao_humor(humor_ano(self.con, ano), resumo),
        ]
        terceiro = self.guardado("no ano", resumo.guardado)
        self.linha_valores.controls = self.cartoes_valores(resumo, terceiro)
        self.linha_graficos.controls = [
            self.cartao_categorias(inicio, fim, (f"{ano - 1}-01-01", inicio), str(ano - 1), resumo.despesas, f"Nenhum gasto em {ano}"),
            self.cartao_meses(ano),
        ]
        self.linha_dicas.controls = [ft.Container(self.cartao_dica(d), col={"md": 6}) for d in dicas_ano(self.con, ano)[:2]]

    def terceiro_mes(self, ano: int, mes: int, resumo) -> tuple[str, str, str]:
        hoje = date.today()
        if (ano, mes) == (hoje.year, hoje.month):
            repo = RepositorioContasFixas(self.con)
            fixas = sum(repo.valor_estimado(f, ano, mes) for f, pago in repo.situacao_mes(ano, mes) if not pago)
            cartoes = sum(max(divida(self.con, c), 0) for c in RepositorioContas(self.con).cartoes())
            return ("Falta pagar este mês", formatar(fixas + cartoes), ft.Icons.PENDING_ACTIONS_ROUNDED)
        return self.guardado("no mês", resumo.guardado)

    @staticmethod
    def guardado(sufixo: str, valor: int) -> tuple[str, str, str]:
        if valor < 0:
            return (f"Tirou dos cofrinhos {sufixo}", formatar(-valor), ft.Icons.SAVINGS_OUTLINED)
        return (f"Guardado {sufixo}", formatar(valor), ft.Icons.SAVINGS_ROUNDED)

    def abrir_mes(self, ano: int, mes: int) -> None:
        self.seletor.definir(ano, mes)
        self.atualizar()

    def cartao_saldo(self, pontos, sufixo, rotulo_ponto, rotulo_inicio, rotulo_fim) -> ft.Container:
        atual = pontos[-1][1]
        variacao = atual - pontos[0][1]
        selo = ft.Container(
            ft.Text(
                f"{formatar(variacao, sinal=True)} {sufixo}",
                size=12,
                font_family=FONTE_SEMI,
                color=COR_RECEITA if variacao >= 0 else COR_DESPESA,
            ),
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            border_radius=20,
            padding=ft.Padding.symmetric(horizontal=10, vertical=3),
        )
        valores = [reais(v) for _, v in pontos]
        minimo, maximo = min(valores), max(valores)
        folga = max((maximo - minimo) * 0.15, 1)
        grafico = fc.LineChart(
            data_series=[
                fc.LineChartData(
                    points=[
                        fc.LineChartDataPoint(
                            x,
                            reais(v),
                            tooltip=fc.LineChartDataPointTooltip(text=f"{rotulo_ponto(x)}\n{formatar(v)}", text_style=estilo_tooltip()),
                        )
                        for x, v in pontos
                    ],
                    curved=True,
                    prevent_curve_over_shooting=True,
                    color=ft.Colors.PRIMARY,
                    stroke_width=3,
                    rounded_stroke_cap=True,
                    below_line_bgcolor=ft.Colors.with_opacity(0.18, ft.Colors.PRIMARY),
                    point=len(pontos) <= 14,
                )
            ],
            min_x=0,
            max_x=max(len(pontos) - 1, 1),
            min_y=minimo - folga,
            max_y=maximo + folga,
            left_axis=fc.ChartAxis(show_labels=False, label_size=0),
            bottom_axis=fc.ChartAxis(show_labels=False, label_size=0),
            horizontal_grid_lines=None,
            vertical_grid_lines=None,
            tooltip=tooltip_linhas(),
            interactive=True,
            expand=True,
        )
        return caixa_viva(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.SAVINGS_ROUNDED, size=18, color=ft.Colors.ON_PRIMARY_CONTAINER),
                                    ft.Text("Saldo atual", color=ft.Colors.ON_PRIMARY_CONTAINER, font_family=FONTE_SEMI),
                                ],
                                spacing=6,
                            ),
                            selo,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Text(formatar(atual), size=32, font_family=FONTE_BLACK),
                    self.detalhe_contas(),
                    self.aviso_cartao(),
                    ft.Container(grafico, expand=True),
                    ft.Row(
                        [
                            ft.Text(rotulo_inicio, size=12, color=ft.Colors.ON_PRIMARY_CONTAINER),
                            ft.Text(rotulo_fim, size=12, color=ft.Colors.ON_PRIMARY_CONTAINER),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                ],
                spacing=4,
            ),
            bgcolor=ft.Colors.PRIMARY_CONTAINER,
            border_radius=RAIO,
            padding=ft.Padding.only(left=18, right=18, top=16, bottom=12),
            height=ALTURA_TOPO,
            on_click=lambda _: self.ir("Contas"),
            tooltip="Ver suas contas",
            col={"md": 8},
        )

    def detalhe_contas(self) -> ft.Control:
        saldos = saldos_por_conta(self.con, ate=amanha())
        itens = [
            (ft.Icons.ACCOUNT_BALANCE_ROUNDED, c.nome, saldos.get(c.id, 0), c.id)
            for c in RepositorioContas(self.con).listar()
            if c.tipo != "cartao" and (saldos.get(c.id, 0) or c.tipo not in ("investimento", "poupanca"))
        ]
        itens += [(ft.Icons.SAVINGS_ROUNDED, nome, valor, None) for nome, valor in cofrinhos_no_saldo(self.con, amanha()).values() if valor]

        def abrir(conta_id):
            if conta_id:
                self.extrato(conta_id=conta_id)
            else:
                self.ir("Cofrinhos")

        return ft.Row(
            [
                ft.Container(
                    ft.Row(
                        [
                            ft.Icon(icone_, size=14, color=ft.Colors.ON_PRIMARY_CONTAINER),
                            ft.Text(nome, size=12, color=ft.Colors.ON_PRIMARY_CONTAINER),
                            ft.Text(formatar(valor), size=12, font_family=FONTE_BOLD, color=COR_DESPESA if valor < 0 else None),
                        ],
                        spacing=6,
                        tight=True,
                    ),
                    bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
                    border_radius=20,
                    padding=ft.Padding.symmetric(horizontal=10, vertical=4),
                    tooltip="Ver cofrinhos" if conta_id is None else "Ver lançamentos desta conta",
                    on_click=lambda _, conta_id=conta_id: abrir(conta_id),
                    ink=True,
                )
                for icone_, nome, valor, conta_id in itens
            ],
            wrap=True,
            spacing=6,
            run_spacing=6,
            visible=len(itens) > 1,
        )

    def aviso_cartao(self) -> ft.Control:
        total = sum(max(divida(self.con, c), 0) for c in RepositorioContas(self.con).cartoes())
        return ft.Row(
            [
                ft.Icon(ft.Icons.CREDIT_CARD_ROUNDED, size=16, color=ft.Colors.ON_PRIMARY_CONTAINER),
                ft.Text(f"{formatar(total)} de cartão para pagar", size=12, color=ft.Colors.ON_PRIMARY_CONTAINER),
                ft.TextButton("Ver fatura", on_click=lambda _: self.ir_para and self.ir_para("Cartões")),
            ],
            spacing=6,
            visible=total > 0,
        )

    def cartao_humor(self, h, resumo) -> ft.Container:
        itens = [
            ft.Image(src=h.mascote, width=92, height=92),
            ft.Text(h.titulo, size=18, font_family=FONTE_BLACK, text_align=ft.TextAlign.CENTER),
            ft.Text(h.texto, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER),
        ]
        if resumo.receitas > 0:
            parte = resumo.despesas / resumo.receitas
            if parte <= 1:
                texto = f"Gastou {parte * 100:.0f}% do que entrou"
            else:
                texto = f"Gastou {formatar(resumo.despesas - resumo.receitas)} a mais do que entrou"
            itens += [
                ft.ProgressBar(
                    value=min(parte, 1),
                    color=COR_RECEITA if parte <= 0.8 else COR_DESPESA,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    bar_height=10,
                    border_radius=6,
                ),
                ft.Text(texto, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ]
        return cartao(
            ft.Column(
                itens,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=6,
            ),
            height=ALTURA_TOPO,
            col={"md": 4},
        )

    def cartoes_valores(self, resumo, terceiro) -> list[ft.Container]:
        def bloco(rotulo, valor, icone_, fundo, texto, borda=None, ao_clicar=None, dica=None):
            return caixa_viva(
                ft.Column(
                    [
                        ft.Row([ft.Icon(icone_, size=18, color=texto), ft.Text(rotulo, color=texto, font_family=FONTE_SEMI)], spacing=6),
                        ft.Text(valor, size=20, font_family=FONTE_BLACK),
                    ],
                    spacing=4,
                ),
                bgcolor=fundo,
                border=borda or ft.Border.all(1.5, ft.Colors.TRANSPARENT),
                border_radius=RAIO,
                padding=16,
                height=ALTURA_VALOR,
                alignment=ft.Alignment.CENTER_LEFT,
                col={"xs": 12, "sm": 4},
                on_click=(lambda _: ao_clicar()) if ao_clicar else None,
                tooltip=dica,
            )

        rotulo, valor, icone_ = terceiro
        if self.por_ano():
            entrou = saiu = (lambda: self.ir("Gráficos")), "Ver o ano nos gráficos"
        else:
            entrou = (lambda: self.extrato(tipo="receita", rotulo="Só entradas")), "Ver o que entrou"
            saiu = (lambda: self.extrato(tipo="despesa", rotulo="Só gastos")), "Ver o que saiu"
        if icone_ == ft.Icons.PENDING_ACTIONS_ROUNDED:
            terceiro_clique = (lambda: self.planejar("fixas")), "Ver contas fixas"
        else:
            terceiro_clique = (lambda: self.ir("Cofrinhos")), "Ver cofrinhos"
        return [
            bloco("Entrou", formatar(resumo.receitas), ft.Icons.SOUTH_WEST_ROUNDED, ft.Colors.SECONDARY_CONTAINER, ft.Colors.ON_SECONDARY_CONTAINER, None, *entrou),
            bloco("Saiu", formatar(resumo.despesas), ft.Icons.NORTH_EAST_ROUNDED, ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER, None, *saiu),
            bloco(rotulo, valor, icone_, ft.Colors.SURFACE_CONTAINER_LOW, ft.Colors.PRIMARY, ft.Border.all(1.5, ft.Colors.PRIMARY), *terceiro_clique),
        ]

    def cartao_categorias(self, inicio, fim, anterior, nome_anterior, total, texto_vazio) -> ft.Container:
        gastos = gastos_por_categoria_periodo(self.con, inicio, fim)
        antes = {g.nome: g.total for g in gastos_por_categoria_periodo(self.con, *anterior)}
        if not gastos:
            corpo = vazio(texto_vazio, "Seu porquinho agradece.")
        else:
            principais = gastos[:7]
            resto = gastos[7:]
            fatias = [(g.total, g.cor) for g in principais]
            if resto:
                fatias.append((sum(g.total for g in resto), "#A8A0A6"))
            grafico_rosca = rosca(fatias, formatar(total), f"{len(gastos)} categorias")

            def variacao(g):
                if not antes:
                    return ft.Container(width=0)
                anterior_valor = antes.get(g.nome, 0)
                if not anterior_valor:
                    return ft.Text("novo", size=11, color=ft.Colors.ON_SURFACE_VARIANT, width=62, text_align=ft.TextAlign.RIGHT)
                taxa = (g.total - anterior_valor) / anterior_valor
                subiu = taxa > 0
                texto = f"{abs(taxa) * 100:.0f}%" if abs(taxa) < 10 else "muito"
                return ft.Row(
                    [
                        ft.Icon(ft.Icons.ARROW_UPWARD_ROUNDED if subiu else ft.Icons.ARROW_DOWNWARD_ROUNDED, size=12, color=COR_DESPESA if subiu else COR_RECEITA),
                        ft.Text(texto, size=11, color=COR_DESPESA if subiu else COR_RECEITA),
                    ],
                    spacing=2,
                    width=62,
                    alignment=ft.MainAxisAlignment.END,
                    tooltip=f"{nome_anterior}: {formatar(anterior_valor)}",
                )

            def abrir_categoria(g):
                if self.por_ano():
                    self.ir("Gráficos")
                else:
                    self.extrato(categoria_id=g.id, rotulo=g.nome)

            def item(g) -> ft.Control:
                barra = ft.ProgressBar(value=g.total / gastos[0].total, color=g.cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, bar_height=5, border_radius=3)
                nome = ft.Text(g.nome, expand=True, font_family=FONTE_SEMI, no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS)
                valor = ft.Text(formatar(g.total), size=13, font_family=FONTE_BOLD)
                if compacto():
                    corpo = ft.Column(
                        [
                            ft.Row([nome, valor], spacing=8),
                            ft.Row([ft.Container(barra, expand=True), variacao(g)], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                        ],
                        spacing=2,
                        expand=True,
                    )
                    conteudo = [bolinha(g.icone, g.cor, 30), corpo]
                else:
                    corpo = ft.Column([ft.Row([nome, valor]), barra], spacing=2, expand=True)
                    conteudo = [bolinha(g.icone, g.cor, 30), corpo, variacao(g)]
                return linha_clicavel(ft.Row(conteudo, spacing=8), lambda g=g: abrir_categoria(g), f"Ver gastos em {g.nome}")

            linhas = [item(g) for g in principais]
            if resto:
                linhas.append(
                    ft.Text(
                        f"Outras {len(resto)} categorias: {formatar(sum(g.total for g in resto))}",
                        size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    )
                )
            corpo = rosca_com_legenda(grafico_rosca, linhas)
        cabecalho = ft.Row(
            [
                subtitulo("Para onde foi"),
                ft.Text(f"comparado a {nome_anterior}", size=12, color=ft.Colors.ON_SURFACE_VARIANT, visible=bool(antes)),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )
        altura = ALTURA_GRAFICOS
        if compacto() and gastos:
            altura = 330 + 50 * (len(principais) + (1 if resto else 0))
        return cartao(ft.Column([cabecalho, corpo], spacing=10), height=altura, col={"md": 6})

    def cartao_meses(self, ano: int) -> ft.Container:
        por_mes = gastos_por_mes(self.con, ano)
        if not por_mes:
            corpo = vazio(f"Sem gastos em {ano}")
        else:
            maior_mes = max(por_mes, key=por_mes.get)
            maior = reais(por_mes[maior_mes])
            media = sum(por_mes.values()) // len(por_mes)
            grafico = fc.BarChart(
                groups=[
                    fc.BarChartGroup(
                        x=m,
                        rods=[
                            fc.BarChartRod(
                                from_y=0,
                                to_y=reais(por_mes.get(m, 0)),
                                width=16,
                                color=ft.Colors.PRIMARY if m == maior_mes else ft.Colors.with_opacity(0.5, ft.Colors.PRIMARY),
                                border_radius=6,
                                tooltip=fc.BarChartRodTooltip(text=f"{MESES[m - 1]}\n{formatar(por_mes.get(m, 0))}", text_style=estilo_tooltip()),
                            )
                        ],
                    )
                    for m in range(1, 13)
                ],
                max_y=maior * 1.1,
                left_axis=fc.ChartAxis(show_labels=False, label_size=0),
                bottom_axis=fc.ChartAxis(
                    labels=[
                        fc.ChartAxisLabel(value=m, label=ft.Text(MESES[m - 1][:3], size=13, color=ft.Colors.ON_SURFACE_VARIANT))
                        for m in range(1, 13)
                    ],
                    label_size=30,
                ),
                horizontal_grid_lines=None,
                vertical_grid_lines=None,
                tooltip=tooltip_barras(),
                interactive=True,
                expand=True,
            )
            corpo = ft.Column(
                [
                    ft.Container(grafico, height=ALTURA_GRAFICOS - 110),
                    ft.Text(
                        f"Mês mais caro: {MESES[maior_mes - 1].lower()}, com {formatar(por_mes[maior_mes])}. Média de {formatar(media)} por mês.",
                        size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                ],
                spacing=4,
            )
        return cartao(ft.Column([subtitulo("Gastos por mês"), corpo], spacing=10), height=ALTURA_GRAFICOS, col={"md": 6})

    def preencher_fixas(self, ano: int, mes: int) -> None:
        repo = RepositorioContasFixas(self.con)
        situacao = repo.situacao_mes(ano, mes)
        faturas = [f for f in (fatura_cartao(self.con, c, ano, mes) for c in RepositorioContas(self.con).cartoes()) if f.total > 0]
        if not situacao and not faturas:
            self.fixas_resumo.value = "Cadastre aluguel, faculdade, assinaturas e outras contas que se repetem todo mês para ir marcando o que já pagou."
            self.fixas.controls = []
            return
        pagas = sum(1 for _, pago in situacao if pago) + sum(1 for f in faturas if f.pago >= f.total)
        falta = sum(repo.valor_estimado(f, ano, mes) for f, pago in situacao if not pago) + sum(max(f.total - f.pago, 0) for f in faturas)
        total_itens = len(situacao) + len(faturas)
        self.fixas_resumo.value = (
            f"{pagas} de {total_itens} pagas" + (f", faltam {formatar(falta)}" if falta else ". Tudo pago!")
        )

        def pagar_com_valor(fixa, caixa):
            campo = ft.TextField(
                label="Quanto foi este mês?",
                prefix=ft.Text("R$ "),
                value=formatar(repo.valor_estimado(fixa, ano, mes)).removeprefix("R$ "),
                autofocus=True,
            )

            def confirmar_valor(_):
                try:
                    repo.pagar(fixa, ano, mes, para_centavos(campo.value))
                except (ValueError, ErroValidacao) as erro:
                    avisar(self._page, str(erro) or "Valor inválido", erro=True)
                    return
                self._page.pop_dialog()
                self.atualizar()
                avisar(self._page, f"{fixa.descricao} marcada como paga")

            def cancelar(_):
                caixa.value = False
                self._page.pop_dialog()
                self.atualizar()

            self._page.show_dialog(
                janela_dialogo(
                    modal=True,
                    title=ft.Text(fixa.descricao),
                    content=campo,
                    actions=[ft.TextButton("Cancelar", on_click=cancelar), ft.FilledButton("Marcar como pago", on_click=confirmar_valor)],
                )
            )

        def marcar(fixa, pago_id):
            def acao(e):
                if e.control.value and not pago_id and fixa.valor_variavel:
                    pagar_com_valor(fixa, e.control)
                    return
                try:
                    if e.control.value and not pago_id:
                        repo.pagar(fixa, ano, mes)
                        texto = f"{fixa.descricao} marcada como paga"
                    elif not e.control.value and pago_id:
                        repo.desfazer(fixa.id, ano, mes)
                        texto = f"{fixa.descricao} voltou para a pagar"
                    else:
                        texto = None
                except ErroValidacao as erro:
                    avisar(self._page, str(erro), erro=True)
                    texto = None
                self.atualizar()
                if texto:
                    avisar(self._page, texto)

            return acao

        def detalhe(fixa):
            partes = ["Sem dia certo" if fixa.dia_flexivel else f"Vence dia {fixa.dia}"]
            numero = fixa.parcela(ano, mes)
            if numero:
                partes.append(f"parcela {numero} de {fixa.parcela_total}")
            if fixa.valor_variavel:
                partes.append("valor médio")
            return ", ".join(partes)

        def valor_pago(fixa, pago_id):
            if pago_id:
                linha = self.con.execute("SELECT valor FROM movimentacao WHERE id = ?", (pago_id,)).fetchone()
                return linha["valor"] if linha else fixa.valor
            return repo.valor_estimado(fixa, ano, mes)

        self.fixas.controls = [
            ft.Row(
                [
                    ft.Checkbox(value=bool(pago), on_change=marcar(fixa, pago)),
                    ft.Column(
                        [
                            ft.Text(fixa.descricao, font_family=FONTE_SEMI, color=ft.Colors.ON_SURFACE_VARIANT if pago else None, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text(detalhe(fixa), size=12, color=ft.Colors.ON_SURFACE_VARIANT, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    ft.Text(formatar(valor_pago(fixa, pago)), font_family=FONTE_BOLD, color=ft.Colors.ON_SURFACE_VARIANT if pago else COR_DESPESA),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
            for fixa, pago in situacao
        ] + [self.linha_fatura(f) for f in faturas]

    def linha_fatura(self, f) -> ft.Row:
        paga = f.pago >= f.total

        def marcar(e):
            texto = None
            try:
                if e.control.value and not paga:
                    marcar_paga(self.con, f)
                    texto = f"Fatura {f.cartao.nome} marcada como paga"
                elif not e.control.value and f.pago:
                    desmarcar_paga(self.con, f)
                    texto = f"Pagamento da fatura {f.cartao.nome} desmarcado"
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
            self.atualizar()
            if texto:
                avisar(self._page, texto)

        return ft.Row(
            [
                ft.Checkbox(value=paga, on_change=marcar),
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.CREDIT_CARD_ROUNDED, size=14, color=ft.Colors.ON_SURFACE_VARIANT),
                                ft.Text(f"Fatura {f.cartao.nome}", font_family=FONTE_SEMI, color=ft.Colors.ON_SURFACE_VARIANT if paga else None, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True),
                            ],
                            spacing=6,
                        ),
                        ft.Text(f"Vence dia {f.vencimento.day}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=0,
                    expand=True,
                ),
                ft.Text(formatar(f.total), font_family=FONTE_BOLD, color=ft.Colors.ON_SURFACE_VARIANT if paga else COR_DESPESA),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def cartao_dica(self, dica) -> ft.Container:
        icone_, fundo, cor = ESTILO_DICA[dica.tipo]
        return cartao(
            ft.Row(
                [
                    ft.Container(
                        ft.Icon(icone_, size=20, color=cor),
                        width=40,
                        height=40,
                        border_radius=13,
                        bgcolor=fundo,
                        alignment=ft.Alignment.CENTER,
                    ),
                    texto_destacado(dica.texto, dica.destaque, dica.cor, expand=True, font_family=FONTE_SEMI),
                ],
                spacing=12,
            ),
        )
