import sqlite3

import flet as ft

from oinc.modelos import TIPOS_CONTA
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.saldo import gastos_por_categoria, resumo_mes, saldos_por_conta
from oinc.telas.componentes import SeletorMes, avisar, cartao, destaque, etiqueta, vazio
from oinc.telas.movimentacoes import FormularioMovimentacao
from oinc.telas.tema import COR_DESPESA, COR_RECEITA
from oinc.util import formatar, formatar_data


def subtitulo(texto: str) -> ft.Text:
    return ft.Text(texto, size=16, weight=ft.FontWeight.BOLD)


class TelaInicio(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, scroll=ft.ScrollMode.AUTO, spacing=16)
        self._page = page
        self.con = con
        self.seletor = SeletorMes(lambda *_: self.recarregar())
        self.destaques = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.categorias = ft.Row(wrap=True, spacing=6, run_spacing=6)
        self.barras = ft.Column(spacing=10)
        self.contas = ft.Column(spacing=0)
        self.ultimas = ft.Column(spacing=0)
        self.controls = [
            ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text("Oi!", size=28, weight=ft.FontWeight.BOLD),
                            ft.Text("Veja como estao suas financas", color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=0,
                    ),
                    ft.FilledButton("Adicionar", icon=ft.Icons.ADD, on_click=self.adicionar),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            self.seletor,
            self.destaques,
            ft.ResponsiveRow(
                [
                    cartao(
                        ft.Column([subtitulo("Para onde foi o dinheiro"), self.categorias, self.barras], spacing=12),
                        col={"md": 7},
                    ),
                    cartao(ft.Column([subtitulo("Contas"), self.contas], spacing=8), col={"md": 5}),
                ],
                spacing=12,
                run_spacing=12,
            ),
            cartao(ft.Column([subtitulo("Ultimos lancamentos"), self.ultimas], spacing=8)),
        ]

    def adicionar(self, _):
        if not RepositorioContas(self.con).listar():
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        FormularioMovimentacao(self._page, self.con, self.atualizar).abrir()

    def atualizar(self) -> None:
        self.recarregar()
        self._page.update()

    def recarregar(self) -> None:
        ano, mes = self.seletor.ano, self.seletor.mes
        resumo = resumo_mes(self.con, ano, mes)
        saldos = saldos_por_conta(self.con)

        self.destaques.controls = [
            destaque(
                "Saldo atual",
                formatar(sum(saldos.values())),
                ft.Colors.PRIMARY_CONTAINER,
                ft.Colors.ON_PRIMARY_CONTAINER,
                ft.Icons.SAVINGS_OUTLINED,
            ),
            destaque(
                "Entrou",
                formatar(resumo.receitas),
                ft.Colors.SECONDARY_CONTAINER,
                ft.Colors.ON_SECONDARY_CONTAINER,
                ft.Icons.ARROW_DOWNWARD,
            ),
            destaque(
                "Saiu",
                formatar(resumo.despesas),
                ft.Colors.ERROR_CONTAINER,
                ft.Colors.ON_ERROR_CONTAINER,
                ft.Icons.ARROW_UPWARD,
            ),
        ]
        for item in self.destaques.controls:
            item.col = {"xs": 12, "sm": 4}

        gastos = gastos_por_categoria(self.con, ano, mes)
        maior = max((g.total for g in gastos), default=0)
        self.categorias.controls = [
            etiqueta(f"{g.nome} {g.total * 100 / resumo.despesas:.0f}%", g.cor) for g in gastos
        ]
        self.barras.controls = [
            ft.Column(
                [
                    ft.Row(
                        [ft.Text(g.nome), ft.Text(formatar(g.total), color=ft.Colors.ON_SURFACE_VARIANT)],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.ProgressBar(
                        value=g.total / maior,
                        color=g.cor,
                        bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                        bar_height=10,
                        border_radius=6,
                    ),
                ],
                spacing=4,
            )
            for g in gastos
        ] or [vazio("Nenhum gasto neste mes", "Seu porquinho agradece.")]

        self.contas.controls = [
            ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text(c.nome, weight=ft.FontWeight.W_500),
                            ft.Text(TIPOS_CONTA[c.tipo], size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=0,
                    ),
                    ft.Text(
                        formatar(saldos.get(c.id, 0)),
                        size=15,
                        weight=ft.FontWeight.W_500,
                        color=COR_DESPESA if saldos.get(c.id, 0) < 0 else None,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                height=52,
            )
            for c in RepositorioContas(self.con).listar()
        ] or [ft.Text("Nenhuma conta cadastrada")]

        movs = RepositorioMovimentacoes(self.con).listar_mes(ano, mes)[:5]
        self.ultimas.controls = [self.linha(m) for m in movs] or [
            vazio("Nada por aqui ainda", "Use o botao Adicionar para registrar um gasto ou uma entrada.")
        ]

    def linha(self, m: dict) -> ft.Row:
        if m["tipo"] == "transferencia":
            cor, icone, valor, cor_valor = ft.Colors.OUTLINE, ft.Icons.SWAP_HORIZ, formatar(m["valor"]), None
            nome = m["descricao"] or "Transferencia"
            detalhe = f"{m['conta_nome']} para {m['conta_destino_nome']}"
        else:
            receita = m["tipo"] == "receita"
            cor = m["categoria_cor"]
            icone = ft.Icons.ARROW_DOWNWARD if receita else ft.Icons.ARROW_UPWARD
            valor = formatar(m["valor"] if receita else -m["valor"], sinal=True)
            cor_valor = COR_RECEITA if receita else COR_DESPESA
            nome = m["descricao"] or m["categoria_nome"]
            detalhe = m["categoria_nome"]
        return ft.Row(
            [
                ft.Container(
                    ft.Icon(icone, size=18, color=cor),
                    width=38,
                    height=38,
                    border_radius=12,
                    bgcolor=ft.Colors.with_opacity(0.18, cor),
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Column(
                    [
                        ft.Text(nome, weight=ft.FontWeight.W_500),
                        ft.Text(f"{formatar_data(m['data'])}   {detalhe}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=0,
                    expand=True,
                ),
                ft.Text(valor, size=15, weight=ft.FontWeight.W_500, color=cor_valor),
            ],
            spacing=12,
            height=56,
        )
