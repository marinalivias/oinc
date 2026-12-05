import sqlite3

import flet as ft

from oinc.modelos import TIPOS_CONTA
from oinc.repositorios.contas import RepositorioContas
from oinc.servicos.saldo import gastos_por_categoria, resumo_mes, saldos_por_conta
from oinc.telas.componentes import COR_DESPESA, COR_RECEITA, SeletorMes, cartao, titulo, vazio
from oinc.util import formatar


class TelaInicio(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=16)
        self._page = page
        self.con = con
        self.seletor = SeletorMes(lambda *_: self.recarregar())
        self.indicadores = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.contas = ft.Column(spacing=4)
        self.gastos = ft.Column(spacing=10)
        self.controls = [
            ft.Row([titulo("Inicio"), self.seletor], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
            self.indicadores,
            ft.ResponsiveRow(
                [
                    ft.Container(
                        cartao(ft.Column([ft.Text("Contas", weight=ft.FontWeight.BOLD), self.contas])),
                        col={"md": 5},
                    ),
                    ft.Container(
                        cartao(ft.Column([ft.Text("Gastos por categoria", weight=ft.FontWeight.BOLD), self.gastos])),
                        col={"md": 7},
                    ),
                ],
                spacing=12,
            ),
        ]

    def indicador(self, rotulo: str, valor: int, cor=None, sinal=False) -> ft.Container:
        return ft.Container(
            cartao(
                ft.Column(
                    [
                        ft.Text(rotulo, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(formatar(valor, sinal), size=22, weight=ft.FontWeight.BOLD, color=cor),
                    ],
                    spacing=4,
                )
            ),
            col={"xs": 12, "sm": 6, "lg": 3},
        )

    def recarregar(self) -> None:
        ano, mes = self.seletor.ano, self.seletor.mes
        resumo = resumo_mes(self.con, ano, mes)
        saldos = saldos_por_conta(self.con)
        total = sum(saldos.values())

        self.indicadores.controls = [
            self.indicador("Saldo atual", total, COR_DESPESA if total < 0 else None),
            self.indicador("Receitas do mes", resumo.receitas, COR_RECEITA),
            self.indicador("Despesas do mes", resumo.despesas, COR_DESPESA),
            self.indicador(
                "Resultado do mes",
                resumo.resultado,
                COR_DESPESA if resumo.resultado < 0 else COR_RECEITA,
                sinal=True,
            ),
        ]

        self.contas.controls = [
            ft.ListTile(
                title=ft.Text(conta.nome),
                subtitle=ft.Text(TIPOS_CONTA[conta.tipo]),
                trailing=ft.Text(
                    formatar(saldos.get(conta.id, 0)),
                    size=15,
                    weight=ft.FontWeight.W_500,
                    color=COR_DESPESA if saldos.get(conta.id, 0) < 0 else None,
                ),
                content_padding=0,
            )
            for conta in RepositorioContas(self.con).listar()
        ] or [ft.Text("Nenhuma conta cadastrada")]

        gastos = gastos_por_categoria(self.con, ano, mes)
        maior = max((g.total for g in gastos), default=0)
        self.gastos.controls = [
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(g.nome),
                            ft.Text(
                                f"{formatar(g.total)}  ({g.total * 100 / resumo.despesas:.0f}%)",
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.ProgressBar(value=g.total / maior, color=g.cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, bar_height=8, border_radius=4),
                ],
                spacing=4,
            )
            for g in gastos
        ] or [vazio("Nenhum gasto neste mes")]
