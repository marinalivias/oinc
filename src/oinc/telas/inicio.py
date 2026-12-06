import calendar
import sqlite3
from datetime import date, datetime

import flet as ft
import flet_charts as fc

from oinc.erros import ErroValidacao
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.cartao import divida
from oinc.servicos.painel import dicas, humor, pode_gastar_por_dia
from oinc.servicos.saldo import (
    amanha,
    cofrinhos_no_saldo,
    evolucao_saldo,
    gastos_por_categoria,
    gastos_por_dia,
    resumo_mes,
    saldos_por_conta,
)
from oinc.telas.componentes import SeletorMes, avisar, bolinha, cartao, data_amigavel, vazio
from oinc.telas.movimentacoes import BarraRapida, FormularioMovimentacao
from oinc.telas.tema import COR_DESPESA, COR_RECEITA, FONTE_BLACK, FONTE_BOLD, FONTE_SEMI, RAIO
from oinc.util import MESES, formatar, para_centavos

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
            self.seletor,
            self.linha_saldo,
            self.linha_valores,
            self.linha_graficos,
            self.linha_dicas,
            cartao(ft.Column([subtitulo("Últimos lançamentos"), self.ultimas], spacing=6)),
        ]

    def adicionar(self, _):
        if not RepositorioContas(self.con).listar():
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        FormularioMovimentacao(self._page, self.con, self.atualizar).abrir()

    def atualizar(self, *_) -> None:
        self.recarregar()
        self._page.update()

    def recarregar(self) -> None:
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

        self.saudacao.value = saudacao()
        self.data.value = hoje_por_extenso()
        self.linha_saldo.controls = [
            self.cartao_saldo(ano, mes, ate_dia),
            self.cartao_humor(ano, mes, resumo),
        ]
        self.linha_valores.controls = self.cartoes_valores(ano, mes, resumo)
        self.linha_graficos.controls = [
            self.cartao_categorias(ano, mes, resumo.despesas),
            self.cartao_dias(ano, mes, dias_no_mes),
        ]
        self.dicas.controls = [self.cartao_dica(d) for d in dicas(self.con, ano, mes)]
        self.preencher_fixas(ano, mes)
        self.linha_dicas.controls = [
            cartao(
                ft.Column(
                    [
                        ft.Row(
                            [
                                subtitulo("Contas do mês"),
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
        movs = RepositorioMovimentacoes(self.con).listar_mes(ano, mes)[:6]
        self.ultimas.controls = [self.linha(m) for m in movs] or [
            vazio("Nada por aqui ainda", "Use o botão Novo lançamento para registrar um gasto ou uma entrada.")
        ]

    def cartao_saldo(self, ano: int, mes: int, ate_dia: int) -> ft.Container:
        pontos = evolucao_saldo(self.con, ano, mes, ate_dia)
        atual = pontos[-1][1]
        variacao = atual - pontos[0][1]
        selo = ft.Container(
            ft.Text(
                f"{formatar(variacao, sinal=True)} no mês",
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
                            dia,
                            reais(v),
                            tooltip=fc.LineChartDataPointTooltip(
                                text=f"{dia}/{mes:02d}\n{formatar(v)}" if dia else f"Início do mês\n{formatar(v)}"
                            ),
                        )
                        for dia, v in pontos
                    ],
                    curved=True,
                    prevent_curve_over_shooting=True,
                    color=ft.Colors.PRIMARY,
                    stroke_width=3,
                    rounded_stroke_cap=True,
                    below_line_bgcolor=ft.Colors.with_opacity(0.18, ft.Colors.PRIMARY),
                    point=False,
                )
            ],
            min_x=0,
            max_x=max(ate_dia, 1),
            min_y=minimo - folga,
            max_y=maximo + folga,
            left_axis=fc.ChartAxis(show_labels=False, label_size=0),
            bottom_axis=fc.ChartAxis(show_labels=False, label_size=0),
            horizontal_grid_lines=None,
            vertical_grid_lines=None,
            interactive=True,
            expand=True,
        )
        nome_mes = MESES[mes - 1][:3].lower()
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
                    ft.Container(grafico, height=110),
                    ft.Row(
                        [
                            ft.Text(f"Início de {MESES[mes - 1].lower()}", size=12, color=ft.Colors.ON_PRIMARY_CONTAINER),
                            ft.Text(
                                "hoje" if ate_dia == date.today().day and (ano, mes) == (date.today().year, date.today().month) else f"{ate_dia} {nome_mes}",
                                size=12,
                                color=ft.Colors.ON_PRIMARY_CONTAINER,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                ],
                spacing=4,
            ),
            bgcolor=ft.Colors.PRIMARY_CONTAINER,
            border_radius=RAIO + 4,
            padding=ft.Padding.only(left=18, right=18, top=16, bottom=12),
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

    def cartao_humor(self, ano: int, mes: int, resumo) -> ft.Container:
        h = humor(self.con, ano, mes)
        itens = [
            ft.Image(src=h.mascote, width=92, height=92),
            ft.Text(h.titulo, size=18, font_family=FONTE_BLACK, text_align=ft.TextAlign.CENTER),
            ft.Text(h.texto, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER),
        ]
        if resumo.receitas > 0:
            parte = resumo.despesas / resumo.receitas
            itens += [
                ft.ProgressBar(
                    value=min(parte, 1),
                    color=COR_RECEITA if parte <= 0.8 else COR_DESPESA,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    bar_height=10,
                    border_radius=6,
                ),
                ft.Text(f"Gastou {parte * 100:.0f}% do que entrou", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ]
        return cartao(
            ft.Column(
                itens,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=6,
            ),
            col={"md": 4},
        )

    def cartoes_valores(self, ano: int, mes: int, resumo) -> list[ft.Container]:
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
                border=borda,
                border_radius=RAIO,
                padding=16,
                col={"xs": 12, "sm": 4},
            )

        diario = pode_gastar_por_dia(self.con, ano, mes)
        if diario is not None:
            terceiro = bloco(
                "Pode gastar por dia",
                formatar(diario),
                ft.Icons.CALENDAR_TODAY_ROUNDED,
                ft.Colors.SURFACE_CONTAINER_LOW,
                ft.Colors.PRIMARY,
                ft.Border.all(1.5, ft.Colors.PRIMARY),
            )
        else:
            terceiro = bloco(
                "Resultado do mês",
                formatar(resumo.resultado, sinal=True),
                ft.Icons.BALANCE_ROUNDED,
                ft.Colors.SURFACE_CONTAINER_LOW,
                ft.Colors.PRIMARY,
                ft.Border.all(1.5, ft.Colors.PRIMARY),
            )
        return [
            bloco("Entrou", formatar(resumo.receitas), ft.Icons.SOUTH_WEST_ROUNDED, ft.Colors.SECONDARY_CONTAINER, ft.Colors.ON_SECONDARY_CONTAINER),
            bloco("Saiu", formatar(resumo.despesas), ft.Icons.NORTH_EAST_ROUNDED, ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER),
            terceiro,
        ]

    def cartao_categorias(self, ano: int, mes: int, total: int) -> ft.Container:
        gastos = gastos_por_categoria(self.con, ano, mes)
        if not gastos:
            corpo = vazio("Nenhum gasto neste mês", "Seu porquinho agradece.")
        else:
            principais = gastos[:5]
            resto = sum(g.total for g in gastos[5:])
            secoes = [fc.PieChartSection(g.total, color=g.cor, radius=22) for g in principais]
            if resto:
                secoes.append(fc.PieChartSection(resto, color=ft.Colors.OUTLINE, radius=22))
            rosca = ft.Stack(
                [
                    fc.PieChart(sections=secoes, center_space_radius=44, sections_space=2, start_degree_offset=-90),
                    ft.Container(
                        ft.Column(
                            [
                                ft.Text("Total", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                                ft.Text(formatar(total).replace(",00", ""), size=14, font_family=FONTE_BLACK),
                            ],
                            spacing=0,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            alignment=ft.MainAxisAlignment.CENTER,
                        ),
                        alignment=ft.Alignment.CENTER,
                    ),
                ],
                width=140,
                height=140,
            )
            legenda = ft.Column(
                [
                    ft.Row(
                        [
                            bolinha(g.icone, g.cor, 30),
                            ft.Text(g.nome, expand=True, font_family=FONTE_SEMI, no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text(f"{g.total * 100 / total:.0f}%", color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=8,
                    )
                    for g in principais
                ],
                spacing=6,
                expand=True,
            )
            corpo = ft.Row([rosca, legenda], spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        return cartao(ft.Column([subtitulo("Para onde foi"), corpo], spacing=10), col={"md": 6})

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
                            tooltip=fc.BarChartRodTooltip(text=f"Dia {dia}\n{formatar(por_dia.get(dia, 0))}"),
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
                interactive=True,
                expand=True,
            )
            corpo = ft.Column(
                [
                    ft.Container(grafico, height=130),
                    ft.Text(
                        f"Dia mais caro: {maior_dia}, com {formatar(por_dia[maior_dia])}",
                        size=12,
                        color=ft.Colors.ON_SURFACE_VARIANT,
                    ),
                ],
                spacing=4,
            )
        return cartao(ft.Column([subtitulo("Gastos por dia"), corpo], spacing=10), col={"md": 6})

    def preencher_fixas(self, ano: int, mes: int) -> None:
        repo = RepositorioContasFixas(self.con)
        situacao = repo.situacao_mes(ano, mes)
        if not situacao:
            self.fixas_resumo.value = "Cadastre aluguel, faculdade, assinaturas e outras contas que se repetem todo mês para ir marcando o que já pagou."
            self.fixas.controls = []
            return
        pagas = sum(1 for _, pago in situacao if pago)
        falta = sum(repo.valor_estimado(f) for f, pago in situacao if not pago)
        self.fixas_resumo.value = (
            f"{pagas} de {len(situacao)} pagas" + (f", faltam {formatar(falta)}" if falta else ". Tudo pago!")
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
        ]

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
                    ft.Text(dica.texto, expand=True, font_family=FONTE_SEMI),
                ],
                spacing=12,
            ),
        )

    def linha(self, m: dict) -> ft.Row:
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
                        ft.Text(f"{data_amigavel(m['data'])}, {detalhe}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=0,
                    expand=True,
                ),
                ft.Text(valor, size=15, font_family=FONTE_BOLD, color=cor_valor),
            ],
            spacing=12,
            height=58,
        )
