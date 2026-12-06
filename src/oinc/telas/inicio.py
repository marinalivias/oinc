import calendar
import sqlite3
from datetime import date, datetime

import flet as ft
import flet_charts as fc

from oinc.erros import ErroValidacao
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.cartao import desmarcar_paga, divida, marcar_paga
from oinc.servicos.cartao import fatura as fatura_cartao
from oinc.servicos.painel import dicas, dicas_ano, humor, humor_ano
from oinc.servicos.saldo import (
    amanha,
    cofrinhos_no_saldo,
    evolucao_ano,
    evolucao_saldo,
    gastos_por_categoria_periodo,
    gastos_por_dia,
    gastos_por_mes,
    resumo_mes,
    resumo_periodo,
    saldos_por_conta,
)
from oinc.telas.componentes import (
    SeletorMes,
    avisar,
    bolinha,
    cartao,
    data_amigavel,
    estilo_tooltip,
    texto_destacado,
    tooltip_barras,
    tooltip_linhas,
    vazio,
)
from oinc.util import intervalo_mes, somar_meses
from oinc.telas.movimentacoes import BarraRapida, FormularioMovimentacao
from oinc.telas.tema import COR_DESPESA, COR_RECEITA, FONTE_BLACK, FONTE_BOLD, FONTE_SEMI, RAIO
from oinc.util import MESES, formatar, formatar_data, para_centavos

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
    def __init__(self, page: ft.Page, con: sqlite3.Connection, ir_para=None):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=14)
        self._page = page
        self.con = con
        self.seletor = SeletorMes(lambda *_: self.atualizar())
        self.modo = ft.SegmentedButton(
            segments=[ft.Segment("mes", label=ft.Text("Mês")), ft.Segment("ano", label=ft.Text("Ano"))],
            selected=["mes"],
            on_change=lambda _: self.atualizar(),
        )
        self.ano = date.today().year
        self.rotulo_ano = ft.Text(str(self.ano), size=16, font_family=FONTE_SEMI)
        self.seletor_ano = ft.Row(
            [
                ft.IconButton(ft.Icons.CHEVRON_LEFT, tooltip="Ano anterior", on_click=lambda _: self.mudar_ano(-1)),
                ft.Container(self.rotulo_ano, width=70, alignment=ft.Alignment.CENTER),
                ft.IconButton(ft.Icons.CHEVRON_RIGHT, tooltip="Próximo ano", on_click=lambda _: self.mudar_ano(1)),
            ],
            spacing=0,
        )
        self.titulo_contas = subtitulo("Contas do mês")
        self.titulo_ultimas = subtitulo("Últimos lançamentos")
        self.saudacao = ft.Text(size=28, font_family=FONTE_BLACK)
        self.data = ft.Text(color=ft.Colors.ON_SURFACE_VARIANT)
        self.linha_saldo = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.linha_valores = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.linha_graficos = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.ir_para = ir_para
        self.linha_dicas = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.fixas = ft.Column(spacing=0)
        self.fixas_resumo = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.dicas = ft.Column(spacing=12)
        self.ultimas = ft.Column(spacing=0)
        self.controls = [
            ft.Row(
                [
                    ft.Column([self.saudacao, self.data], spacing=0),
                    ft.FilledButton(
                        "Novo lançamento",
                        icon=ft.Icons.ADD_ROUNDED,
                        on_click=self.adicionar,
                        style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=20, vertical=16)),
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            BarraRapida(page, con, self.atualizar),
            ft.Row([self.modo, self.seletor, self.seletor_ano], spacing=16, wrap=True),
            self.linha_saldo,
            self.linha_valores,
            self.linha_graficos,
            self.linha_dicas,
            cartao(ft.Column([self.titulo_ultimas, self.ultimas], spacing=6)),
        ]

    def adicionar(self, _):
        if not RepositorioContas(self.con).listar():
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        FormularioMovimentacao(self._page, self.con, self.atualizar).abrir()

    def mudar_ano(self, passo: int) -> None:
        self.ano += passo
        self.atualizar()

    def por_ano(self) -> bool:
        return self.modo.selected[0] == "ano"

    def atualizar(self, *_) -> None:
        self.recarregar()
        self._page.update()

    def recarregar(self) -> None:
        self.saudacao.value = saudacao()
        self.data.value = hoje_por_extenso()
        ano_modo = self.por_ano()
        self.seletor.visible = not ano_modo
        self.seletor_ano.visible = ano_modo
        self.rotulo_ano.value = str(self.ano)
        if ano_modo:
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
        self.linha_graficos.controls = [
            self.cartao_categorias(inicio, fim, ant, nome_ant, resumo.despesas, f"Nenhum gasto em {MESES[mes - 1].lower()}"),
            self.cartao_dias(ano, mes, dias_no_mes),
        ]
        self.dicas.controls = [self.cartao_dica(d) for d in dicas(self.con, ano, mes)]
        self.preencher_fixas(ano, mes)
        self.titulo_contas.value = "Contas do mês"
        self.linha_dicas.controls = [
            cartao(
                ft.Column(
                    [
                        ft.Row(
                            [
                                self.titulo_contas,
                                ft.TextButton(
                                    "Gerenciar",
                                    icon=ft.Icons.TUNE_ROUNDED,
                                    on_click=lambda _: self.ir_para and self.ir_para("Planejamento"),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        self.fixas_resumo,
                        self.fixas,
                    ],
                    spacing=4,
                ),
                col={"md": 6},
            ),
            ft.Container(self.dicas, col={"md": 6}),
        ]
        self.titulo_ultimas.value = "Últimos lançamentos"
        movs = RepositorioMovimentacoes(self.con).listar_mes(ano, mes)[:6]
        self.ultimas.controls = [self.linha(m) for m in movs] or [
            vazio("Nada por aqui ainda", "Use o botão Novo lançamento para registrar um gasto ou uma entrada.")
        ]

    def recarregar_ano(self) -> None:
        ano = self.ano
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
        self.dicas.controls = [self.cartao_dica(d) for d in dicas_ano(self.con, ano)]
        self.linha_dicas.controls = [
            cartao(ft.Column([subtitulo(f"Mês a mês em {ano}"), self.resumo_meses(ano)], spacing=6), col={"md": 6}),
            ft.Container(self.dicas, col={"md": 6}),
        ]
        self.titulo_ultimas.value = f"Maiores gastos de {ano}"
        maiores = RepositorioMovimentacoes(self.con)._listar(
            "AND m.tipo = 'despesa' AND m.data >= ? AND m.data < ?", [inicio, fim]
        )
        maiores = sorted(maiores, key=lambda m: -m["valor"])[:6]
        self.ultimas.controls = [self.linha(m, mostrar_ano=True) for m in maiores] or [vazio(f"Nenhum gasto em {ano}")]

    def terceiro_mes(self, ano: int, mes: int, resumo) -> tuple[str, str, str]:
        hoje = date.today()
        if (ano, mes) == (hoje.year, hoje.month):
            repo = RepositorioContasFixas(self.con)
            fixas = sum(repo.valor_estimado(f) for f, pago in repo.situacao_mes(ano, mes) if not pago)
            cartoes = sum(max(divida(self.con, c), 0) for c in RepositorioContas(self.con).cartoes())
            return ("Falta pagar este mês", formatar(fixas + cartoes), ft.Icons.PENDING_ACTIONS_ROUNDED)
        return self.guardado("no mês", resumo.guardado)

    @staticmethod
    def guardado(sufixo: str, valor: int) -> tuple[str, str, str]:
        if valor < 0:
            return (f"Tirou dos cofrinhos {sufixo}", formatar(-valor), ft.Icons.SAVINGS_OUTLINED)
        return (f"Guardado {sufixo}", formatar(valor), ft.Icons.SAVINGS_ROUNDED)

    def resumo_meses(self, ano: int) -> ft.Control:
        linhas = []
        resumos = [(m, resumo_mes(self.con, ano, m)) for m in range(1, 13)]
        maior = max((abs(r.resultado) for _, r in resumos), default=0) or 1
        for m, r in resumos:
            if not (r.receitas or r.despesas):
                continue
            positivo = r.resultado >= 0
            linhas.append(
                ft.Container(
                    ft.Row(
                        [
                            ft.Text(MESES[m - 1][:3], width=36, font_family=FONTE_SEMI),
                            ft.Container(
                                ft.ProgressBar(
                                    value=abs(r.resultado) / maior,
                                    color=COR_RECEITA if positivo else COR_DESPESA,
                                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                                    bar_height=8,
                                    border_radius=4,
                                ),
                                expand=True,
                            ),
                            ft.Text(
                                formatar(r.resultado, sinal=True),
                                width=110,
                                text_align=ft.TextAlign.RIGHT,
                                size=13,
                                font_family=FONTE_BOLD,
                                color=COR_RECEITA if positivo else COR_DESPESA,
                            ),
                        ],
                        spacing=10,
                    ),
                    on_click=lambda _, mes=m: self.abrir_mes(ano, mes),
                    ink=True,
                    border_radius=8,
                    padding=ft.Padding.symmetric(vertical=4, horizontal=4),
                    tooltip=f"Entrou {formatar(r.receitas)}, saiu {formatar(r.despesas)}. Clique para ver o mês.",
                )
            )
        return ft.Column(linhas or [vazio(f"Nenhum lançamento em {ano}")], spacing=2)

    def abrir_mes(self, ano: int, mes: int) -> None:
        self.modo.selected = ["mes"]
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
        return ft.Container(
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
            col={"md": 8},
        )

    def detalhe_contas(self) -> ft.Control:
        saldos = saldos_por_conta(self.con, ate=amanha())
        itens = [
            (ft.Icons.ACCOUNT_BALANCE_ROUNDED, c.nome, saldos.get(c.id, 0))
            for c in RepositorioContas(self.con).listar()
            if c.tipo != "cartao" and (saldos.get(c.id, 0) or c.tipo not in ("investimento", "poupanca"))
        ]
        itens += [(ft.Icons.SAVINGS_ROUNDED, nome, valor) for nome, valor in cofrinhos_no_saldo(self.con, amanha()).values() if valor]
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
                    tooltip="Caixinha que conta no saldo" if icone_ == ft.Icons.SAVINGS_ROUNDED else "Conta",
                )
                for icone_, nome, valor in itens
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
        def bloco(rotulo, valor, icone_, fundo, texto, borda=None):
            return ft.Container(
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
            )

        rotulo, valor, icone_ = terceiro
        return [
            bloco("Entrou", formatar(resumo.receitas), ft.Icons.SOUTH_WEST_ROUNDED, ft.Colors.SECONDARY_CONTAINER, ft.Colors.ON_SECONDARY_CONTAINER),
            bloco("Saiu", formatar(resumo.despesas), ft.Icons.NORTH_EAST_ROUNDED, ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER),
            bloco(rotulo, valor, icone_, ft.Colors.SURFACE_CONTAINER_LOW, ft.Colors.PRIMARY, ft.Border.all(1.5, ft.Colors.PRIMARY)),
        ]

    def cartao_categorias(self, inicio, fim, anterior, nome_anterior, total, texto_vazio) -> ft.Container:
        gastos = gastos_por_categoria_periodo(self.con, inicio, fim)
        antes = {g.nome: g.total for g in gastos_por_categoria_periodo(self.con, *anterior)}
        if not gastos:
            corpo = vazio(texto_vazio, "Seu porquinho agradece.")
        else:
            principais = gastos[:7]
            resto = gastos[7:]
            secoes = [
                fc.PieChartSection(
                    g.total,
                    color=g.cor,
                    radius=26,
                    title=f"{g.total * 100 / total:.0f}%" if g.total / total >= 0.08 else "",
                    title_style=ft.TextStyle(size=11, color=ft.Colors.WHITE, font_family=FONTE_BOLD),
                )
                for g in principais
            ]
            if resto:
                secoes.append(fc.PieChartSection(sum(g.total for g in resto), color=ft.Colors.OUTLINE, radius=26))
            rosca = ft.Stack(
                [
                    fc.PieChart(sections=secoes, center_space_radius=54, sections_space=2, start_degree_offset=-90),
                    ft.Container(
                        ft.Column(
                            [
                                ft.Text("Total", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                                ft.Text(formatar(total), size=15, font_family=FONTE_BLACK),
                                ft.Text(f"{len(gastos)} categorias", size=11, color=ft.Colors.ON_SURFACE_VARIANT),
                            ],
                            spacing=0,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            alignment=ft.MainAxisAlignment.CENTER,
                        ),
                        alignment=ft.Alignment.CENTER,
                    ),
                ],
                width=180,
                height=180,
            )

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

            linhas = [
                ft.Row(
                    [
                        bolinha(g.icone, g.cor, 30),
                        ft.Column(
                            [
                                ft.Row(
                                    [
                                        ft.Text(g.nome, expand=True, font_family=FONTE_SEMI, no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS),
                                        ft.Text(formatar(g.total), size=13, font_family=FONTE_BOLD),
                                    ]
                                ),
                                ft.ProgressBar(value=g.total / gastos[0].total, color=g.cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, bar_height=5, border_radius=3),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        variacao(g),
                    ],
                    spacing=8,
                )
                for g in principais
            ]
            if resto:
                linhas.append(
                    ft.Text(
                        f"Outras {len(resto)} categorias: {formatar(sum(g.total for g in resto))}",
                        size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    )
                )
            corpo = ft.ResponsiveRow(
                [
                    ft.Container(rosca, alignment=ft.Alignment.CENTER, col={"xs": 12, "lg": 5}),
                    ft.Container(ft.Column(linhas, spacing=8), col={"xs": 12, "lg": 7}),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
            )
        cabecalho = ft.Row(
            [
                subtitulo("Para onde foi"),
                ft.Text(f"comparado a {nome_anterior}", size=12, color=ft.Colors.ON_SURFACE_VARIANT, visible=bool(antes)),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )
        return cartao(ft.Column([cabecalho, corpo], spacing=10, scroll=ft.ScrollMode.AUTO), height=ALTURA_GRAFICOS, col={"md": 6})

    def cartao_dias(self, ano: int, mes: int, dias_no_mes: int) -> ft.Container:
        por_dia = gastos_por_dia(self.con, ano, mes)
        if not por_dia:
            corpo = vazio("Sem gastos por enquanto")
        else:
            maior_dia = max(por_dia, key=por_dia.get)
            maior = reais(por_dia[maior_dia])
            grupos = [
                fc.BarChartGroup(
                    x=dia,
                    rods=[
                        fc.BarChartRod(
                            from_y=0,
                            to_y=reais(por_dia.get(dia, 0)),
                            width=7,
                            color=ft.Colors.PRIMARY if dia == maior_dia else ft.Colors.with_opacity(0.45, ft.Colors.PRIMARY),
                            border_radius=4,
                            tooltip=fc.BarChartRodTooltip(text=f"Dia {dia}\n{formatar(por_dia.get(dia, 0))}", text_style=estilo_tooltip()),
                        )
                    ],
                )
                for dia in range(1, dias_no_mes + 1)
            ]
            grafico = fc.BarChart(
                groups=grupos,
                max_y=maior,
                group_spacing=3,
                left_axis=fc.ChartAxis(show_labels=False, label_size=0),
                bottom_axis=fc.ChartAxis(
                    labels=[
                        fc.ChartAxisLabel(value=d, label=ft.Text(str(d), size=11, color=ft.Colors.ON_SURFACE_VARIANT))
                        for d in (1, 10, 20, dias_no_mes)
                    ],
                    label_size=22,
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
                        f"Dia mais caro: {maior_dia}, com {formatar(por_dia[maior_dia])}",
                        size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                ],
                spacing=4,
            )
        return cartao(ft.Column([subtitulo("Gastos por dia"), corpo], spacing=10), height=ALTURA_GRAFICOS, col={"md": 6})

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
                        fc.ChartAxisLabel(value=m, label=ft.Text(MESES[m - 1][:1], size=11, color=ft.Colors.ON_SURFACE_VARIANT))
                        for m in range(1, 13)
                    ],
                    label_size=22,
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
        falta = sum(repo.valor_estimado(f) for f, pago in situacao if not pago) + sum(max(f.total - f.pago, 0) for f in faturas)
        total_itens = len(situacao) + len(faturas)
        self.fixas_resumo.value = (
            f"{pagas} de {total_itens} pagas" + (f", faltam {formatar(falta)}" if falta else ". Tudo pago!")
        )

        def pagar_com_valor(fixa, caixa):
            campo = ft.TextField(
                label="Quanto foi este mês?",
                prefix=ft.Text("R$ "),
                value=formatar(repo.valor_estimado(fixa)).removeprefix("R$ "),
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

            def cancelar(_):
                caixa.value = False
                self._page.pop_dialog()
                self.atualizar()

            self._page.show_dialog(
                ft.AlertDialog(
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
                    elif not e.control.value and pago_id:
                        repo.desfazer(fixa.id, ano, mes)
                except ErroValidacao as erro:
                    avisar(self._page, str(erro), erro=True)
                self.atualizar()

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
            return repo.valor_estimado(fixa)

        self.fixas.controls = [
            ft.Row(
                [
                    ft.Checkbox(value=bool(pago), on_change=marcar(fixa, pago)),
                    ft.Column(
                        [
                            ft.Text(fixa.descricao, font_family=FONTE_SEMI, color=ft.Colors.ON_SURFACE_VARIANT if pago else None),
                            ft.Text(detalhe(fixa), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    ft.Text(formatar(valor_pago(fixa, pago)), font_family=FONTE_BOLD, color=ft.Colors.ON_SURFACE_VARIANT if pago else COR_DESPESA),
                ],
                height=50,
            )
            for fixa, pago in situacao
        ] + [self.linha_fatura(f) for f in faturas]

    def linha_fatura(self, f) -> ft.Row:
        paga = f.pago >= f.total

        def marcar(e):
            try:
                if e.control.value and not paga:
                    marcar_paga(self.con, f)
                elif not e.control.value and f.pago:
                    desmarcar_paga(self.con, f)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
            self.atualizar()

        return ft.Row(
            [
                ft.Checkbox(value=paga, on_change=marcar),
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.CREDIT_CARD_ROUNDED, size=14, color=ft.Colors.ON_SURFACE_VARIANT),
                                ft.Text(f"Fatura {f.cartao.nome}", font_family=FONTE_SEMI, color=ft.Colors.ON_SURFACE_VARIANT if paga else None),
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
            height=50,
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

    def linha(self, m: dict, mostrar_ano: bool = False) -> ft.Row:
        if m["tipo"] == "transferencia":
            marca = bolinha("swap_horiz_rounded", ft.Colors.OUTLINE)
            valor, cor_valor = formatar(m["valor"]), None
            nome = m["descricao"] or "Transferência"
            detalhe = f"{m['conta_nome']} para {m['conta_destino_nome']}"
        else:
            receita = m["tipo"] == "receita"
            marca = bolinha(m["categoria_icone"], m["categoria_cor"])
            valor = formatar(m["valor"] if receita else -m["valor"], sinal=True)
            cor_valor = COR_RECEITA if receita else COR_DESPESA
            nome = m["descricao"] or m["categoria_nome"]
            detalhe = m["categoria_nome"]
        return ft.Row(
            [
                marca,
                ft.Column(
                    [
                        ft.Text(nome, font_family=FONTE_SEMI),
                        ft.Text(
                            f"{formatar_data(m['data']) if mostrar_ano else data_amigavel(m['data'])}, {detalhe}",
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                    ],
                    spacing=0,
                    expand=True,
                ),
                ft.Text(valor, size=15, font_family=FONTE_BOLD, color=cor_valor),
            ],
            spacing=12,
            height=58,
        )
