import sqlite3
from dataclasses import replace
from datetime import date

import flet as ft
import flet_charts as fc

from oinc.erros import ErroValidacao
from oinc.modelos import TIPOS_CONTA, Conta, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.cofrinhos import RepositorioCofrinhos
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.cartao import comprometido, divida
from oinc.servicos.saldo import amanha, saldos_por_conta
from oinc.telas.componentes import (
    janela_dialogo,
    par,
    compacto,
    caixa_viva,
    ComoFunciona,
    COR_DESPESA,
    COR_RECEITA,
    CORES,
    avisar,
    bolinha,
    cartao,
    confirmar,
    estilo_tooltip,
    realce,
    titulo,
    tooltip_linhas,
    vazio,
)
from oinc.telas.movimentacoes import FormularioMovimentacao
from oinc.telas.tema import FONTE_BLACK, FONTE_BOLD, FONTE_SEMI, RAIO
from oinc.util import MESES, formatar, intervalo_mes, para_centavos, somar_meses

ICONES_CONTA = {
    "corrente": "account_balance_rounded",
    "poupanca": "savings_rounded",
    "dinheiro": "payments_rounded",
    "cartao": "credit_card_rounded",
    "investimento": "trending_up_rounded",
}
COR_PADRAO = "#7DB4E6"


class TelaContas(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection, abrir_lancamentos=None, ir_para=None):
        super().__init__(expand=True, spacing=14, scroll=ft.ScrollMode.AUTO)
        self._page = page
        self.con = con
        self.repo = RepositorioContas(con)
        self.abrir_lancamentos = abrir_lancamentos
        self.ir_para = ir_para
        self.resumo = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.grade = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.cartoes = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.titulo_cartoes = ft.Text("Cartões de crédito", size=16, font_family=FONTE_BOLD)
        self.controls = [
            ft.Row(
                [
                    titulo("Contas"),
                    ft.Row(
                        [
                            ft.OutlinedButton("Transferir", icon=ft.Icons.SWAP_HORIZ_ROUNDED, on_click=lambda _: self.transferir()),
                            ft.FilledButton("Nova conta", icon=ft.Icons.ADD, on_click=lambda _: self.abrir_formulario()),
                        ],
                        spacing=8,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                wrap=compacto(),
                run_spacing=10,
            ),
            self.resumo,
            self.grade,
            self.titulo_cartoes,
            self.cartoes,
            ComoFunciona(
                "Contas são os lugares onde o seu dinheiro fica: banco, carteira, poupança. Saldo inicial é quanto a conta tinha "
                "quando você começou a usar o app. Se usa um lugar só, deixe só uma conta e o app nem pergunta a conta nos lançamentos. "
                "Tudo somado é o dinheiro das contas mais o dos cofrinhos, menos o que falta pagar de cartão.",
                "Como funcionam as contas?",
            ),
        ]

    def atualizar(self, *_):
        self.recarregar()
        self._page.update()

    def movimento_mes(self, ano: int, mes: int) -> dict[str, tuple[int, int]]:
        inicio, fim = intervalo_mes(ano, mes)
        resultado: dict[str, list[int]] = {}
        for linha in self.con.execute(
            "SELECT conta_id, conta_destino_id, tipo, valor FROM movimentacao WHERE excluido = 0 AND data >= ? AND data < ?",
            (inicio, fim),
        ).fetchall():
            if linha["tipo"] == "receita":
                resultado.setdefault(linha["conta_id"], [0, 0])[0] += linha["valor"]
            elif linha["tipo"] == "despesa":
                resultado.setdefault(linha["conta_id"], [0, 0])[1] += linha["valor"]
            else:
                resultado.setdefault(linha["conta_id"], [0, 0])[1] += linha["valor"]
                resultado.setdefault(linha["conta_destino_id"], [0, 0])[0] += linha["valor"]
        return {k: (v[0], v[1]) for k, v in resultado.items()}

    def historico(self) -> list[tuple[str, dict[str, int]]]:
        hoje = date.today()
        pontos = []
        for i in range(5, 0, -1):
            ano, mes = somar_meses(hoje.year, hoje.month, -i + 1)
            pontos.append((MESES[somar_meses(ano, mes, -1)[1] - 1][:3], saldos_por_conta(self.con, ate=f"{ano:04d}-{mes:02d}-01")))
        pontos.append(("Hoje", saldos_por_conta(self.con, ate=amanha())))
        return pontos

    def recarregar(self) -> None:
        todas = self.repo.listar()
        contas = [c for c in todas if c.tipo != "cartao"]
        cartoes = [c for c in todas if c.tipo == "cartao"]
        saldos = saldos_por_conta(self.con, ate=amanha())
        cofrinhos = RepositorioCofrinhos(self.con).total_guardado()
        no_saldo = sum(saldos.get(c.id, 0) for c in contas)
        a_pagar = sum(max(divida(self.con, c), 0) for c in cartoes)
        patrimonio = no_saldo + cofrinhos - a_pagar

        def numero(rotulo, valor, icone_, fundo, cor, ajuda):
            return caixa_viva(
                ft.Column(
                    [
                        ft.Row([ft.Icon(icone_, size=18, color=cor), ft.Text(rotulo, color=cor, font_family=FONTE_SEMI)], spacing=6),
                        ft.Text(formatar(valor), size=17 if compacto() else 22, font_family=FONTE_BLACK, no_wrap=True),
                        ft.Text(ajuda, size=11, color=cor, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    ],
                    spacing=2,
                ),
                bgcolor=fundo,
                border_radius=RAIO,
                padding=12 if compacto() else 16,
                col={"xs": 6, "lg": 3},
            )

        self.resumo.controls = [
            numero("Nas contas", no_saldo, ft.Icons.ACCOUNT_BALANCE_ROUNDED, ft.Colors.SECONDARY_CONTAINER, ft.Colors.ON_SECONDARY_CONTAINER, f"{len(contas)} conta(s)"),
            numero("Nos cofrinhos", cofrinhos, ft.Icons.SAVINGS_ROUNDED, ft.Colors.TERTIARY_CONTAINER, ft.Colors.ON_TERTIARY_CONTAINER, "dinheiro guardado"),
            numero("Cartão a pagar", a_pagar, ft.Icons.CREDIT_CARD_ROUNDED, ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER, "faturas em aberto"),
            numero("Tudo somado", patrimonio, ft.Icons.DIAMOND_ROUNDED, ft.Colors.PRIMARY_CONTAINER, ft.Colors.ON_PRIMARY_CONTAINER, "contas + cofrinhos - cartão"),
        ]

        hoje = date.today()
        movimento = self.movimento_mes(hoje.year, hoje.month)
        historico = self.historico()
        self.grade.controls = [self.cartao_conta(c, saldos.get(c.id, 0), movimento.get(c.id, (0, 0)), historico, no_saldo) for c in contas] or [
            cartao(vazio("Nenhuma conta cadastrada", "Crie uma conta para começar a registrar."))
        ]
        self.titulo_cartoes.visible = bool(cartoes)
        self.cartoes.controls = [self.cartao_credito(c) for c in cartoes]

    def cartao_conta(self, conta: Conta, saldo: int, movimento, historico, total: int) -> ft.Container:
        cor = conta.cor or COR_PADRAO
        entrou, saiu = movimento
        valores = [(nome, s.get(conta.id, 0)) for nome, s in historico]
        minimo = min(v for _, v in valores) / 100
        maximo = max(v for _, v in valores) / 100
        folga = max((maximo - minimo) * 0.2, 1)
        grafico = fc.LineChart(
            data_series=[
                fc.LineChartData(
                    points=[
                        fc.LineChartDataPoint(i, round(v / 100, 2), tooltip=fc.LineChartDataPointTooltip(text=f"{nome}\n{formatar(v)}", text_style=estilo_tooltip()))
                        for i, (nome, v) in enumerate(valores)
                    ],
                    curved=True,
                    prevent_curve_over_shooting=True,
                    color=cor,
                    stroke_width=3,
                    below_line_bgcolor=ft.Colors.with_opacity(0.15, cor),
                    point=True,
                )
            ],
            min_y=minimo - folga,
            max_y=maximo + folga,
            left_axis=fc.ChartAxis(show_labels=False, label_size=0),
            bottom_axis=fc.ChartAxis(
                labels=[fc.ChartAxisLabel(value=i, label=ft.Text(nome, size=13, color=ft.Colors.ON_SURFACE_VARIANT)) for i, (nome, _) in enumerate(valores)],
                label_size=30,
            ),
            horizontal_grid_lines=None,
            vertical_grid_lines=None,
            tooltip=tooltip_linhas(),
            interactive=True,
            expand=True,
        )
        parte = saldo / total if total > 0 and saldo > 0 else 0
        acoes = [
            ft.PopupMenuItem(content="Ver lançamentos", icon=ft.Icons.RECEIPT_LONG_ROUNDED, on_click=lambda _: self.abrir_lancamentos and self.abrir_lancamentos(conta.id)),
            ft.PopupMenuItem(content="Transferir desta conta", icon=ft.Icons.SWAP_HORIZ_ROUNDED, on_click=lambda _: self.transferir(conta.id)),
            ft.PopupMenuItem(content="Atualizar saldo", icon=ft.Icons.TRENDING_UP_ROUNDED, on_click=lambda _: self.atualizar_saldo(conta, saldo)),
            ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _: self.abrir_formulario(conta)),
            ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _: self.excluir(conta)),
        ]
        return realce(
            ft.Container(
                ft.Column(
                    [
                        ft.Row(
                            [
                                bolinha(ICONES_CONTA.get(conta.tipo), cor, 46),
                                ft.Column(
                                    [
                                        ft.Text(conta.nome, size=16, font_family=FONTE_BOLD),
                                        ft.Text(TIPOS_CONTA[conta.tipo], size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                                    ],
                                    spacing=0,
                                    expand=True,
                                ),
                                ft.PopupMenuButton(items=acoes, icon=ft.Icons.MORE_VERT_ROUNDED),
                            ],
                            spacing=10,
                        ),
                        ft.Row(
                            [
                                ft.Text(formatar(saldo), size=26, font_family=FONTE_BLACK, color=COR_DESPESA if saldo < 0 else None),
                                ft.Text(f"{parte * 100:.0f}% do seu dinheiro" if parte else "", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.END,
                        ),
                        ft.ProgressBar(value=parte, color=cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, bar_height=6, border_radius=4),
                        ft.Row(
                            [
                                ft.Row([ft.Icon(ft.Icons.SOUTH_WEST_ROUNDED, size=14, color=COR_RECEITA), ft.Text(f"Entrou {formatar(entrou)}", size=12)], spacing=4),
                                ft.Row([ft.Icon(ft.Icons.NORTH_EAST_ROUNDED, size=14, color=COR_DESPESA), ft.Text(f"Saiu {formatar(saiu)}", size=12)], spacing=4),
                                ft.Text("este mês", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                            ]
                            + (
                                [
                                    ft.Row(
                                        [
                                            ft.Icon(ft.Icons.TRENDING_UP_ROUNDED, size=14, color=COR_RECEITA),
                                            ft.Text(f"Rende cerca de {formatar(round(saldo * conta.rendimento / 100))} por mês", size=12),
                                        ],
                                        spacing=4,
                                    )
                                ]
                                if conta.rendimento and saldo > 0
                                else []
                            ),
                            spacing=12,
                            wrap=True,
                        ),
                        ft.Container(grafico, height=130),
                    ],
                    spacing=8,
                ),
                padding=18,
                border_radius=RAIO,
                bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
                border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
                on_click=lambda _: self.abrir_lancamentos and self.abrir_lancamentos(conta.id),
                tooltip="Clique para ver os lançamentos desta conta",
                height=360,
                col={"xs": 12, "md": 6, "xl": 4},
            )
        )

    def cartao_credito(self, c: Conta) -> ft.Container:
        aberto = max(divida(self.con, c), 0)
        usado = max(comprometido(self.con, c), 0)
        linhas = [
            ft.Row(
                [
                    bolinha("credit_card_rounded", c.cor or "#A89BE6", 40),
                    ft.Column(
                        [ft.Text(c.nome, font_family=FONTE_BOLD), ft.Text(f"Fecha dia {c.dia_fechamento}, vence dia {c.dia_vencimento}", size=12, color=ft.Colors.ON_SURFACE_VARIANT)],
                        spacing=0,
                        expand=True,
                    ),
                    ft.TextButton("Ver fatura", on_click=lambda _: self.ir_para and self.ir_para("Cartões")),
                ],
                spacing=10,
            ),
            ft.Row(
                [ft.Text("A pagar", color=ft.Colors.ON_SURFACE_VARIANT), ft.Text(formatar(aberto), size=18, font_family=FONTE_BLACK, color=COR_DESPESA if aberto else None)],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
        ]
        if c.limite:
            linhas += [
                ft.ProgressBar(value=min(usado / c.limite, 1), color=COR_DESPESA if usado > c.limite * 0.8 else ft.Colors.PRIMARY, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, bar_height=8, border_radius=5),
                ft.Text(f"Limite usado {formatar(usado)} de {formatar(c.limite)}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ]
        return cartao(ft.Column(linhas, spacing=8), height=170, col={"xs": 12, "md": 6, "xl": 4})

    def transferir(self, de: str | None = None) -> None:
        contas = [c for c in self.repo.listar() if c.tipo != "cartao"]
        if len(contas) < 2:
            avisar(self._page, "Para transferir, você precisa de pelo menos duas contas.", erro=True, titulo_aviso="Só tem uma conta")
            return
        origem = de or contas[0].id
        destino = next(c.id for c in contas if c.id != origem)
        FormularioMovimentacao(
            self._page,
            self.con,
            self.atualizar,
            inicial=Movimentacao("transferencia", 0, date.today().isoformat(), origem, conta_destino_id=destino),
        ).abrir()

    def abrir_formulario(self, conta: Conta | None = None) -> None:
        if conta and conta.tipo == "cartao":
            self.ir_para and self.ir_para("Cartões")
            return
        nome = ft.TextField(label="Nome", value=conta.nome if conta else "", hint_text="Conta corrente, Carteira, Poupança...", autofocus=True, expand=True)
        tipo = ft.Dropdown(
            label="Tipo",
            options=[ft.DropdownOption(key=k, text=v) for k, v in TIPOS_CONTA.items() if k != "cartao"],
            value=conta.tipo if conta else "corrente",
            expand=True,
        )
        saldo = ft.TextField(
            label="Saldo inicial",
            prefix=ft.Text("R$ "),
            value=formatar(conta.saldo_inicial).replace("R$ ", "") if conta else "0,00",
            helper="Quanto tinha quando começou a usar o app",
            expand=True,
        )
        rende = ft.TextField(
            label="Rende por mês (%)",
            value=f"{conta.rendimento:.2f}".replace(".", ",") if conta and conta.rendimento else "",
            hint_text="Ex.: 0,85",
            helper="Vazio se não rende. 100% do CDI dá uns 0,85",
            suffix=ft.Text("%"),
            expand=True,
        )
        cores = {COR_PADRAO: "Azul", **CORES}
        cor = ft.Dropdown(
            label="Cor",
            options=[ft.DropdownOption(key=k, text=v, leading_icon=ft.Icon(ft.Icons.CIRCLE, color=k)) for k, v in cores.items()],
            value=(conta.cor if conta and conta.cor in cores else COR_PADRAO),
            expand=True,
        )

        def salvar(_):
            try:
                valor = para_centavos(saldo.value)
            except ValueError:
                saldo.error = "Valor inválido"
                dialogo.update()
                return
            try:
                taxa = float(rende.value.replace("%", "").replace(",", ".").strip()) if (rende.value or "").strip() else None
            except ValueError:
                rende.error = "Use um número, como 0,85"
                dialogo.update()
                return
            nova = replace(conta, nome=nome.value, tipo=tipo.value, saldo_inicial=valor, cor=cor.value, rendimento=taxa) if conta else Conta(
                nome=nome.value, tipo=tipo.value, saldo_inicial=valor, cor=cor.value, rendimento=taxa
            )
            try:
                self.repo.salvar(nova)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self._page.pop_dialog()
            self.atualizar()
            avisar(self._page, f"Conta {nova.nome} {'atualizada' if conta else 'criada'}")

        dialogo = janela_dialogo(
            modal=True,
            title=ft.Text("Editar conta" if conta else "Nova conta"),
            content=ft.Container(ft.Column([ft.Row([nome]), par(tipo, cor), ft.Row([saldo]), ft.Row([rende])], tight=True, spacing=14), width=460),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                ft.FilledButton("Salvar", on_click=salvar),
            ],
        )
        self._page.show_dialog(dialogo)

    def atualizar_saldo(self, conta: Conta, saldo_atual: int) -> None:
        campo = ft.TextField(
            label="Saldo no banco agora",
            prefix=ft.Text("R$ "),
            value=formatar(saldo_atual).replace("R$ ", ""),
            helper="A diferença vira rendimento ou ajuste",
            autofocus=True,
        )

        def confirmar_saldo(_):
            try:
                real = para_centavos(campo.value)
            except ValueError:
                campo.error = "Valor inválido"
                dialogo.update()
                return
            diferenca = real - saldo_atual
            self._page.pop_dialog()
            if diferenca == 0:
                avisar(self._page, f"O saldo de {conta.nome} já estava certo")
                return
            categorias = RepositorioCategorias(self.con).listar()
            if diferenca > 0:
                tipo, nome_categoria, descricao = "receita", "Rendimentos", "Rendimento"
            else:
                tipo, nome_categoria, descricao = "despesa", "Outros gastos", "Ajuste de saldo"
            categoria = next((c for c in categorias if c.nome == nome_categoria and c.tipo == tipo), None)
            RepositorioMovimentacoes(self.con).salvar(
                Movimentacao(
                    tipo=tipo,
                    valor=abs(diferenca),
                    data=date.today().isoformat(),
                    conta_id=conta.id,
                    descricao=descricao,
                    categoria_id=categoria.id if categoria else None,
                )
            )
            self.atualizar()
            if diferenca > 0:
                avisar(self._page, f"{conta.nome} rendeu {formatar(diferenca)}")
            else:
                avisar(self._page, f"Saldo de {conta.nome} ajustado em {formatar(diferenca)}")

        campo.on_submit = confirmar_saldo
        dialogo = janela_dialogo(
            modal=True,
            title=ft.Text(f"Atualizar saldo de {conta.nome}"),
            content=ft.Container(campo, width=400),
            actions=[ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()), ft.FilledButton("Atualizar", on_click=confirmar_saldo)],
        )
        self._page.show_dialog(dialogo)

    def excluir(self, conta: Conta) -> None:
        def executar():
            try:
                self.repo.excluir(conta.id)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self.atualizar()
            avisar(self._page, f"Conta {conta.nome} excluída")

        confirmar(self._page, "Excluir conta", f"Deseja excluir a conta {conta.nome}?", executar)
