import sqlite3

import flet as ft
import flet_charts as fc

from oinc.servicos.anual import categorias_ano, historico, medias, meses_do_ano, por_metodo
from oinc.telas.componentes import compacto, SeletorPeriodo, caixa_viva, rosca, rosca_com_legenda, bolinha, cartao, estilo_tooltip, linha_filtros, titulo, tooltip_barras, tooltip_linhas, vazio
from oinc.telas.tema import COR_DESPESA, COR_RECEITA, FONTE_BLACK, FONTE_BOLD, FONTE_SEMI, RAIO
from oinc.util import MESES, formatar

CORES_METODO = ["#7DB4E6", "#F5B66B", "#E88AA8", "#7CC79A", "#A89BE6", "#A8A0A6"]


def subtitulo(texto: str) -> ft.Text:
    return ft.Text(texto, size=16, font_family=FONTE_BOLD)


class TelaGraficos(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection, abrir_mes=None):
        super().__init__(expand=True, spacing=14, scroll=ft.ScrollMode.AUTO)
        self._page = page
        self.con = con
        self.abrir_mes = abrir_mes
        self.seletor = SeletorPeriodo(lambda *_: self.atualizar(), modos=("ano",))
        self.medias = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.barras = ft.Container(height=230)
        self.categorias = ft.Column(spacing=8)
        self.metodos = ft.Column(expand=True)
        self.historico = ft.Column(spacing=0)
        self.cartao_metodos = cartao(ft.Column([subtitulo("Como você pagou"), self.metodos], spacing=10), height=440, col={"md": 6})
        self.controls = [
            titulo("Gráficos"),
            linha_filtros(self.seletor),
            self.medias,
            cartao(
                ft.Column(
                    [
                        subtitulo("O ano mês a mês"),
                        self.barras,
                        ft.Row(
                            [self.legenda(ft.Colors.SECONDARY, "Entrou"), self.legenda(ft.Colors.ERROR, "Saiu"), self.legenda(ft.Colors.TERTIARY, "Guardou")],
                            spacing=16,
                        ),
                    ],
                    spacing=10,
                )
            ),
            ft.ResponsiveRow(
                [
                    cartao(ft.Column([subtitulo("Gastos por categoria no ano"), self.categorias], spacing=10, scroll=ft.ScrollMode.AUTO), height=440, col={"md": 6}),
                    self.cartao_metodos,
                ],
                spacing=12,
                run_spacing=12,
            ),
            cartao(
                ft.Column(
                    [
                        subtitulo("Histórico de todos os meses"),
                        ft.Text("Clique num mês para ver os detalhes no Início.", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        self.historico,
                    ],
                    spacing=6,
                )
            ),
        ]

    @staticmethod
    def legenda(cor, texto):
        return ft.Row([ft.Container(width=12, height=12, bgcolor=cor, border_radius=4), ft.Text(texto, size=12)], spacing=6)

    @property
    def ano(self) -> int:
        return self.seletor.ano

    def atualizar(self, *_):
        self.recarregar()
        self._page.update()

    def recarregar(self) -> None:
        meses = meses_do_ano(self.con, self.ano)
        m = medias([r for _, r in meses])
        resultado = sum(r.resultado for _, r in meses)
        guardado = sum(r.guardado for _, r in meses)

        def numero(rotulo, valor, fundo, cor, icone):
            if compacto():
                return caixa_viva(
                    ft.Row(
                        [
                            ft.Icon(icone, size=18, color=cor),
                            ft.Text(rotulo, color=cor, font_family=FONTE_SEMI, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text(valor, size=16, font_family=FONTE_BLACK),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    bgcolor=fundo,
                    border_radius=RAIO,
                    padding=ft.Padding.symmetric(horizontal=14, vertical=12),
                    col={"xs": 12},
                )
            return caixa_viva(
                ft.Column(
                    [
                        ft.Row([ft.Icon(icone, size=18, color=cor), ft.Text(rotulo, color=cor, font_family=FONTE_SEMI)], spacing=6),
                        ft.Text(valor, size=16 if compacto() else 20, font_family=FONTE_BLACK, no_wrap=True),
                    ],
                    spacing=4,
                ),
                bgcolor=fundo,
                border_radius=RAIO,
                padding=12 if compacto() else 16,
                height=92,
                col={"xs": 6, "md": 3},
            )

        self.medias.controls = [
            numero("Renda média", formatar(m.receitas), ft.Colors.SECONDARY_CONTAINER, ft.Colors.ON_SECONDARY_CONTAINER, ft.Icons.SOUTH_WEST_ROUNDED),
            numero("Gasto médio", formatar(m.despesas), ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER, ft.Icons.NORTH_EAST_ROUNDED),
            numero("Guardado no ano", formatar(guardado), ft.Colors.TERTIARY_CONTAINER, ft.Colors.ON_TERTIARY_CONTAINER, ft.Icons.SAVINGS_ROUNDED),
            numero(
                "Resultado do ano",
                formatar(resultado, sinal=True),
                ft.Colors.PRIMARY_CONTAINER,
                ft.Colors.ON_PRIMARY_CONTAINER,
                ft.Icons.BALANCE_ROUNDED,
            ),
        ]

        maior = max([max(r.receitas, r.despesas, r.guardado) for _, r in meses] + [1])
        if not m.meses:
            self.barras.content = vazio(f"Nenhum lançamento em {self.ano}")
        else:
            self.barras.content = fc.BarChart(
                groups=[
                    fc.BarChartGroup(
                        x=mes,
                        spacing=2,
                        rods=[
                            fc.BarChartRod(
                                from_y=0,
                                to_y=round(valor / 100, 2),
                                width=5 if compacto() else 12,
                                color=cor,
                                border_radius=3,
                                tooltip=fc.BarChartRodTooltip(text=f"{MESES[mes - 1]}\n{nome}: {formatar(valor)}", text_style=estilo_tooltip()),
                            )
                            for valor, cor, nome in (
                                (r.receitas, ft.Colors.SECONDARY, "Entrou"),
                                (r.despesas, ft.Colors.ERROR, "Saiu"),
                                (r.guardado, ft.Colors.TERTIARY, "Guardou"),
                            )
                        ],
                    )
                    for mes, r in meses
                ],
                max_y=round(maior / 100 * 1.1, 2),
                group_spacing=6 if compacto() else 10,
                left_axis=fc.ChartAxis(show_labels=False, label_size=0),
                bottom_axis=fc.ChartAxis(
                    labels=[
                        fc.ChartAxisLabel(value=mes, label=ft.Text(MESES[mes - 1][:1] if compacto() else MESES[mes - 1][:3], size=12 if compacto() else 13, color=ft.Colors.ON_SURFACE_VARIANT))
                        for mes in range(1, 13)
                    ],
                    label_size=30,
                ),
                horizontal_grid_lines=fc.ChartGridLines(color=ft.Colors.OUTLINE_VARIANT, width=1, dash_pattern=[3, 3]),
                vertical_grid_lines=None,
                tooltip=tooltip_barras(),
            interactive=True,
                expand=True,
            )

        gastos = categorias_ano(self.con, self.ano)
        total = sum(g.total for g in gastos) or 1
        topo = gastos[0].total if gastos else 1
        self.categorias.controls = [
            ft.Row(
                [
                    bolinha(g.icone, g.cor, 30),
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text(g.nome, font_family=FONTE_SEMI),
                                    ft.Text(f"{formatar(g.total)}  ({g.total * 100 / total:.0f}%)", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            ),
                            ft.ProgressBar(value=g.total / topo, color=g.cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, bar_height=6, border_radius=4),
                        ],
                        spacing=3,
                        expand=True,
                    ),
                ],
                spacing=10,
            )
            for g in gastos[:10]
        ] or [vazio("Sem gastos neste ano")]

        metodos = por_metodo(self.con, f"{self.ano}-01-01", f"{self.ano + 1}-01-01")
        soma = sum(v for _, v in metodos) or 1
        if metodos:
            legenda = [
                ft.Row(
                    [
                        ft.Container(width=14, height=14, border_radius=7, bgcolor=CORES_METODO[i % len(CORES_METODO)]),
                        ft.Text(nome, size=15, expand=True, font_family=FONTE_SEMI),
                        ft.Column(
                            [
                                ft.Text(formatar(v), size=14, font_family=FONTE_BOLD),
                                ft.Text(f"{v * 100 / soma:.0f}%", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                            ],
                            spacing=0,
                            horizontal_alignment=ft.CrossAxisAlignment.END,
                        ),
                    ],
                    spacing=10,
                )
                for i, (nome, v) in enumerate(metodos)
            ]
            if compacto():
                self.cartao_metodos.height = 330 + 56 * len(metodos)
            self.metodos.controls = [
                rosca_com_legenda(rosca([(v, CORES_METODO[i % len(CORES_METODO)]) for i, (_, v) in enumerate(metodos)], formatar(soma)), legenda)
            ]
        else:
            self.metodos.controls = [vazio("Sem gastos neste ano")]

        def linha(ano, mes, r):
            if compacto():
                return ft.Container(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text(f"{MESES[mes - 1]} {ano}", expand=True, font_family=FONTE_SEMI),
                                    ft.Text(formatar(r.resultado, sinal=True), font_family=FONTE_BOLD, color=COR_RECEITA if r.resultado >= 0 else COR_DESPESA),
                                    ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color=ft.Colors.ON_SURFACE_VARIANT),
                                ],
                                spacing=6,
                            ),
                            ft.Row(
                                [
                                    ft.Text(f"Entrou {formatar(r.receitas)}", color=COR_RECEITA, size=12),
                                    ft.Text(f"Saiu {formatar(r.despesas)}", color=COR_DESPESA, size=12),
                                ],
                                spacing=12,
                                wrap=True,
                            ),
                        ],
                        spacing=2,
                    ),
                    padding=ft.Padding.symmetric(vertical=10, horizontal=4),
                    border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
                    on_click=lambda _: self.abrir_mes and self.abrir_mes(ano, mes),
                    ink=True,
                )
            return ft.Container(
                ft.Row(
                    [
                        ft.Text(f"{MESES[mes - 1]} {ano}", width=140, font_family=FONTE_SEMI),
                        ft.Text(f"Entrou {formatar(r.receitas)}", expand=True, color=COR_RECEITA, size=13),
                        ft.Text(f"Saiu {formatar(r.despesas)}", expand=True, color=COR_DESPESA, size=13),
                        ft.Text(f"Guardou {formatar(r.guardado)}", expand=True, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(
                            formatar(r.resultado, sinal=True),
                            width=120,
                            text_align=ft.TextAlign.RIGHT,
                            font_family=FONTE_BOLD,
                            color=COR_RECEITA if r.resultado >= 0 else COR_DESPESA,
                        ),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=8,
                ),
                padding=ft.Padding.symmetric(vertical=10, horizontal=4),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
                on_click=lambda _: self.abrir_mes and self.abrir_mes(ano, mes),
                ink=True,
            )

        self.historico.controls = [linha(a, ms, r) for a, ms, r in historico(self.con)] or [vazio("Nenhum mês registrado ainda")]
