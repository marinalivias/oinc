import sqlite3
from datetime import date

import flet as ft
import flet_charts as fc

from oinc.erros import ErroValidacao
from oinc.modelos import Conta
from oinc.repositorios.contas import RepositorioContas
from oinc.servicos import cartao as servico
from oinc.telas.componentes import (
    janela_dialogo,
    par,
    compacto,
    caixa_viva,
    confirmar,
    estilo_tooltip,
    tooltip_barras,
    tooltip_linhas,
    COR_DESPESA,
    COR_RECEITA,
    CampoData,
    Navegador,
    linha_filtros,
    avisar,
    bolinha,
    cartao,
    data_amigavel,
    titulo,
    vazio,
)
from oinc.telas.movimentacoes import FormularioMovimentacao, mov_de
from oinc.telas.tema import FONTE_BLACK, FONTE_BOLD, FONTE_SEMI, RAIO
from oinc.util import MESES, formatar, para_centavos, somar_meses

CORES_SITUACAO = {
    "Paga": (ft.Colors.SECONDARY_CONTAINER, ft.Colors.ON_SECONDARY_CONTAINER),
    "Aberta": (ft.Colors.PRIMARY_CONTAINER, ft.Colors.ON_PRIMARY_CONTAINER),
    "Fechada": (ft.Colors.TERTIARY_CONTAINER, ft.Colors.ON_TERTIARY_CONTAINER),
    "Atrasada": (ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER),
    "Paga em parte": (ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER),
    "Sem gastos": (ft.Colors.SURFACE_CONTAINER_HIGHEST, ft.Colors.ON_SURFACE_VARIANT),
}


def subtitulo(texto: str) -> ft.Text:
    return ft.Text(texto, size=16, font_family=FONTE_BOLD)


def dia_mes(d: date) -> str:
    return f"{d.day} de {MESES[d.month - 1].lower()}"


class TelaCartoes(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, spacing=14, scroll=ft.ScrollMode.AUTO)
        self._page = page
        self.con = con
        self.repo = RepositorioContas(con)
        self.cartao_id: str | None = None
        self.ano = self.mes = None
        self.escolha = ft.Row(spacing=8, wrap=True)
        self.navegador = Navegador(self.mover, largura=190 if compacto() else 260, anterior="Fatura anterior", proximo="Próxima fatura")
        self.rotulo = self.navegador.rotulo
        self.corpo = ft.Column(spacing=14)
        self.controls = [
            ft.Row(
                [titulo("Cartões"), ft.FilledButton("Novo cartão", icon=ft.Icons.ADD, on_click=lambda _: self.formulario())],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                wrap=compacto(),
                run_spacing=10,
            ),
            self.escolha,
            linha_filtros(self.navegador),
            self.corpo,
        ]

    def atualizar(self, *_):
        self.recarregar()
        self._page.update()

    def mover(self, passo: int) -> None:
        if self.ano:
            self.ano, self.mes = somar_meses(self.ano, self.mes, passo)
            self.atualizar()

    def escolher(self, cartao_id: str) -> None:
        self.cartao_id = cartao_id
        self.ano = self.mes = None
        self.atualizar()

    def fatura_inicial(self, c: Conta) -> tuple[int, int]:
        ano, mes = servico.fatura_atual(self.con, c)
        anterior = servico.fatura(self.con, c, *somar_meses(ano, mes, -1))
        if servico.fatura(self.con, c, ano, mes).total <= 0 and anterior.situacao() not in ("Paga", "Sem gastos"):
            return anterior.ano, anterior.mes
        return ano, mes

    def recarregar(self) -> None:
        cartoes = self.repo.cartoes()
        if not cartoes:
            self.escolha.controls = []
            self.rotulo.value = ""
            self.corpo.controls = [
                cartao(
                    ft.Column(
                        [
                            vazio(
                                "Nenhum cartão cadastrado",
                                "Cadastre seu cartão de crédito com o dia de fechamento e de vencimento, ou importe o PDF da fatura em Lançamentos.",
                            ),
                            ft.Row([ft.FilledButton("Cadastrar cartão", icon=ft.Icons.ADD, on_click=lambda _: self.formulario())], alignment=ft.MainAxisAlignment.CENTER),
                        ]
                    )
                )
            ]
            return
        if self.cartao_id not in {c.id for c in cartoes}:
            self.cartao_id = cartoes[0].id
        c = next(x for x in cartoes if x.id == self.cartao_id)
        self.escolha.controls = [
            ft.Chip(
                label=ft.Text(x.nome),
                leading=ft.Icon(ft.Icons.CREDIT_CARD_ROUNDED, size=18),
                selected=x.id == c.id,
                on_select=lambda e, i=x.id: self.escolher(i),
            )
            for x in cartoes
        ] + [ft.IconButton(ft.Icons.EDIT_ROUNDED, tooltip="Editar cartão", on_click=lambda _: self.formulario(c))]
        if self.ano is None:
            self.ano, self.mes = self.fatura_inicial(c)
        f = servico.fatura(self.con, c, self.ano, self.mes)
        self.rotulo.value = f"Fatura {MESES[f.mes - 1][:3].lower()}/{f.ano}" if compacto() else f.nome
        self.corpo.controls = [self.resumo(c, f), self.analise(c, f)]

    def resumo(self, c: Conta, f) -> ft.Control:
        situacao = f.situacao()
        fundo, cor = CORES_SITUACAO[situacao]
        restante = max(f.total - f.pago, 0)
        hoje = date.today()
        if situacao == "Aberta":
            prazo = f"Fecha em {dia_mes(f.fechamento)} e vence em {dia_mes(f.vencimento)}"
        else:
            prazo = f"Fechou em {dia_mes(f.fechamento)}, vence em {dia_mes(f.vencimento)}"
            if situacao == "Fechada":
                dias = (f.vencimento - hoje).days
                prazo += f" ({'hoje' if dias == 0 else 'falta 1 dia' if dias == 1 else f'faltam {dias} dias'})"
        botoes = []
        if restante > 0:
            botoes.append(ft.FilledButton("Marcar como paga", icon=ft.Icons.TASK_ALT_ROUNDED, on_click=lambda _: self.marcar_paga(f)))
            botoes.append(ft.TextButton("Pagar outro valor", icon=ft.Icons.EDIT_ROUNDED, on_click=lambda _: self.pagar(f, restante)))
        elif f.pago > 0:
            botoes.append(ft.OutlinedButton("Desmarcar pagamento", icon=ft.Icons.UNDO_ROUNDED, on_click=lambda _: self.desmarcar(f)))
        principal = caixa_viva(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Row([ft.Icon(ft.Icons.CREDIT_CARD_ROUNDED, color=ft.Colors.ON_PRIMARY_CONTAINER), ft.Text(c.nome, font_family=FONTE_SEMI, color=ft.Colors.ON_PRIMARY_CONTAINER)], spacing=8),
                            ft.Container(
                                ft.Text(situacao, size=12, font_family=FONTE_BOLD, color=cor),
                                bgcolor=fundo,
                                border_radius=20,
                                padding=ft.Padding.symmetric(horizontal=12, vertical=4),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Text(formatar(f.total), size=34, font_family=FONTE_BLACK),
                    ft.Text(prazo, color=ft.Colors.ON_PRIMARY_CONTAINER),
                    ft.Text(f"Pago: {formatar(f.pago)}", size=12, color=ft.Colors.ON_PRIMARY_CONTAINER, visible=f.pago > 0),
                    ft.Row(botoes, wrap=True, spacing=4, run_spacing=4),
                    ft.Container(height=8) if compacto() else ft.Container(expand=True),
                    *self.bloco_limite(c),
                ],
                spacing=6,
            ),
            bgcolor=ft.Colors.PRIMARY_CONTAINER,
            border_radius=RAIO + 4,
            padding=18,
            height=None if compacto() else 320,
            col={"md": 7},
        )
        return ft.ResponsiveRow([principal, self.cartao_faturas(c, f)], spacing=12, run_spacing=12)

    def bloco_limite(self, c: Conta) -> list[ft.Control]:
        divida = servico.divida(self.con, c)
        compromisso = servico.comprometido(self.con, c)
        futuras = max(compromisso - divida, 0)
        texto = ft.Colors.ON_PRIMARY_CONTAINER
        dias = f"Fecha dia {c.dia_fechamento}, vence dia {c.dia_vencimento}"
        if futuras:
            dias += f", {formatar(futuras)} em parcelas futuras"
        itens = []
        if c.limite:
            usado = max(compromisso, 0)
            itens += [
                ft.Row(
                    [
                        ft.Text(f"Limite usado {formatar(usado)}", size=13, color=texto),
                        ft.Text(f"Disponível {formatar(max(c.limite - usado, 0))}", size=13, font_family=FONTE_SEMI, color=texto),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    wrap=True,
                    run_spacing=2,
                ),
                ft.ProgressBar(
                    value=min(usado / c.limite, 1),
                    color=COR_DESPESA if usado > c.limite * 0.8 else ft.Colors.PRIMARY,
                    bgcolor=ft.Colors.with_opacity(0.25, ft.Colors.ON_PRIMARY_CONTAINER),
                    bar_height=10,
                    border_radius=8,
                ),
            ]
        itens.append(ft.Text(dias, size=12, color=texto))
        return itens

    def cartao_faturas(self, c: Conta, f) -> ft.Container:
        historico = [servico.fatura(self.con, c, *somar_meses(f.ano, f.mes, i)) for i in range(-5, 7)]
        maior_total = max((h.total for h in historico), default=0) or 1
        grafico = fc.BarChart(
            groups=[
                fc.BarChartGroup(
                    x=i,
                    rods=[
                        fc.BarChartRod(
                            from_y=0,
                            to_y=round(max(h.total, 0) / 100, 2),
                            width=10 if compacto() else 16,
                            color=ft.Colors.PRIMARY if (h.ano, h.mes) == (f.ano, f.mes) else (
                                ft.Colors.with_opacity(0.35, ft.Colors.PRIMARY) if i > 5 else ft.Colors.with_opacity(0.6, ft.Colors.PRIMARY)
                            ),
                            border_radius=6,
                            tooltip=fc.BarChartRodTooltip(text=f"{MESES[h.mes - 1]}\n{formatar(h.total)}", text_style=estilo_tooltip()),
                        )
                    ],
                )
                for i, h in enumerate(historico)
            ],
            max_y=round(maior_total / 100 * 1.15, 2),
            left_axis=fc.ChartAxis(show_labels=False, label_size=0),
            bottom_axis=fc.ChartAxis(
                labels=[
                    fc.ChartAxisLabel(value=i, label=ft.Text(MESES[h.mes - 1][:1] if compacto() else MESES[h.mes - 1][:3], size=12 if compacto() else 13, color=ft.Colors.ON_SURFACE_VARIANT))
                    for i, h in enumerate(historico)
                ],
                label_size=30,
            ),
            horizontal_grid_lines=None,
            vertical_grid_lines=None,
            tooltip=tooltip_barras(),
            interactive=True,
            expand=True,
        )

        return cartao(
            ft.Column(
                [
                    subtitulo("Faturas"),
                    ft.Text("Anteriores e próximas, já com as parcelas lançadas", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.Container(grafico, expand=True),
                ],
                spacing=6,
            ),
            height=320,
            col={"md": 5},
        )

    def analise(self, c: Conta, f) -> ft.Control:
        gastos = [m for m in f.compras if m["tipo"] == "despesa"]
        categorias: dict[str, list] = {}
        for m in gastos:
            nome = m["categoria_pai_nome"] or m["categoria_nome"] or "Sem categoria"
            atual = categorias.setdefault(nome, [0, m["categoria_icone"], m["categoria_cor"] or "#A8A0A6"])
            atual[0] += m["valor"]
        topo = max((v[0] for v in categorias.values()), default=1)
        por_categoria = [
            ft.Row(
                [
                    bolinha(icone_, cor, 30),
                    ft.Column(
                        [
                            ft.Row([ft.Text(nome, size=13, expand=True), ft.Text(formatar(valor), size=13, font_family=FONTE_SEMI)]),
                            ft.ProgressBar(value=valor / topo, color=cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, bar_height=6, border_radius=4),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                ],
                spacing=8,
            )
            for nome, (valor, icone_, cor) in sorted(categorias.items(), key=lambda x: -x[1][0])
        ] or [ft.Text("Nenhuma compra nesta fatura.", color=ft.Colors.ON_SURFACE_VARIANT)]

        def linha(m):
            receita = m["tipo"] == "receita"
            selos = []
            if m.get("parcela_total"):
                selos.append(
                    ft.Container(
                        ft.Text(f"{m['parcela_numero']}/{m['parcela_total']}", size=11, color=ft.Colors.ON_PRIMARY_CONTAINER),
                        bgcolor=ft.Colors.PRIMARY_CONTAINER,
                        border_radius=10,
                        padding=ft.Padding.symmetric(horizontal=7, vertical=1),
                    )
                )
            return ft.Container(
                ft.Row(
                    [
                        bolinha(m["categoria_icone"], m["categoria_cor"] or "#A8A0A6", 34),
                        ft.Column(
                            [
                                ft.Row([ft.Text(m["descricao"], font_family=FONTE_SEMI, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True)] + selos, spacing=6),
                                ft.Text(f"{data_amigavel(m['data'])}, {m['categoria_nome'] or ''}", size=12, color=ft.Colors.ON_SURFACE_VARIANT, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                            ],
                            spacing=0,
                            expand=True,
                        ),
                        ft.Text(
                            formatar(m["valor"] if receita else -m["valor"], sinal=True),
                            font_family=FONTE_BOLD,
                            color=COR_RECEITA if receita else COR_DESPESA,
                        ),
                    ],
                    spacing=12,
                ),
                padding=ft.Padding.symmetric(vertical=6),
                on_click=lambda _: FormularioMovimentacao(self._page, self.con, self.atualizar, mov_de(m)).abrir(),
                ink=True,
                border_radius=10,
            )

        compras = sorted(f.compras, key=lambda m: m["data"], reverse=True)
        altura = max(260, min(560, 70 + 52 * max(len(compras), len(por_categoria))))
        return ft.ResponsiveRow(
            [
                cartao(
                    ft.Column(
                        [subtitulo("Compras da fatura")] + ([linha(m) for m in compras] or [vazio("Nada nesta fatura ainda")]),
                        spacing=2,
                        scroll=ft.ScrollMode.AUTO,
                    ),
                    height=altura,
                    col={"md": 7},
                ),
                cartao(
                    ft.Column([subtitulo("Por categoria")] + por_categoria, spacing=10, scroll=ft.ScrollMode.AUTO),
                    height=altura,
                    col={"md": 5},
                ),
            ],
            spacing=12,
            run_spacing=12,
            vertical_alignment=ft.CrossAxisAlignment.START,
        )

    def marcar_paga(self, f) -> None:
        try:
            valor = servico.marcar_paga(self.con, f)
        except ErroValidacao as erro:
            avisar(self._page, str(erro), erro=True)
            return
        conta = self.repo.obter(servico.conta_padrao_pagamento(self.con, f.cartao))
        avisar(self._page, f"{f.nome} marcada como paga: {formatar(valor)} saindo de {conta.nome if conta else 'sua conta'}")
        self.atualizar()

    def desmarcar(self, f) -> None:
        def executar():
            servico.desmarcar_paga(self.con, f)
            self.atualizar()
            avisar(self._page, "Pagamento desmarcado")

        confirmar(
            self._page,
            "Desmarcar pagamento",
            f"Os pagamentos da {f.nome.lower()} ({formatar(f.pago)}) serão excluídos e o valor volta para a conta.",
            executar,
        )

    def pagar(self, f, restante: int) -> None:
        contas = [c for c in self.repo.listar() if c.tipo != "cartao"]
        if not contas:
            avisar(self._page, "Cadastre a conta de onde sai o pagamento primeiro.", erro=True)
            return
        valor = ft.TextField(label="Valor", prefix=ft.Text("R$ "), value=formatar(restante).removeprefix("R$ "), expand=True)
        data = CampoData(self._page, expand=True)
        conta = ft.Dropdown(
            label="Pagar com a conta",
            options=[ft.DropdownOption(key=c.id, text=c.nome) for c in contas],
            value=next((c.id for c in contas if c.nome.lower().split()[0] in f.cartao.nome.lower()), contas[0].id),
            expand=True,
        )

        def confirmar(_):
            try:
                centavos = para_centavos(valor.value)
                servico.pagar(self.con, f, conta.value, centavos, data.data_iso())
            except (ValueError, ErroValidacao) as erro:
                avisar(self._page, str(erro) or "Valor inválido", erro=True)
                return
            self._page.pop_dialog()
            self.atualizar()
            avisar(self._page, f"Pagamento de {formatar(centavos)} registrado")

        self._page.show_dialog(
            janela_dialogo(
                modal=True,
                title=ft.Text(f"Pagar a {f.nome.lower()}"),
                content=ft.Container(
                    ft.Column(
                        [
                            ft.Text("O pagamento sai da conta como transferência para o cartão. Ele não conta como gasto de novo, porque as compras já foram lançadas.", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                            par(valor, data),
                            ft.Row([conta]),
                        ],
                        tight=True,
                        spacing=14,
                    ),
                    width=460,
                ),
                actions=[ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()), ft.FilledButton("Pagar", on_click=confirmar)],
            )
        )

    def formulario(self, c: Conta | None = None) -> None:
        nome = ft.TextField(label="Nome", value=c.nome if c else "", hint_text="Ex.: Cartão de crédito", autofocus=True, expand=True)
        fechamento = ft.TextField(label="Dia de fechamento", value=str(c.dia_fechamento) if c else "", input_filter=ft.NumbersOnlyInputFilter(), expand=True)
        vencimento = ft.TextField(label="Dia de vencimento", value=str(c.dia_vencimento) if c else "", input_filter=ft.NumbersOnlyInputFilter(), expand=True)
        limite = ft.TextField(label="Limite (opcional)", prefix=ft.Text("R$ "), value=formatar(c.limite).removeprefix("R$ ") if c and c.limite else "", expand=True)

        def salvar(_):
            try:
                valor_limite = para_centavos(limite.value) if (limite.value or "").strip() else None
                novo = Conta(
                    nome=nome.value,
                    tipo="cartao",
                    saldo_inicial=c.saldo_inicial if c else 0,
                    dia_fechamento=int(fechamento.value or 0),
                    dia_vencimento=int(vencimento.value or 0),
                    limite=valor_limite,
                )
                if c:
                    novo.id = c.id
                self.repo.salvar(novo)
            except (ValueError, ErroValidacao) as erro:
                avisar(self._page, str(erro) or "Confira os valores", erro=True)
                return
            self._page.pop_dialog()
            self.cartao_id = novo.id
            self.ano = self.mes = None
            self.atualizar()
            avisar(self._page, f"Cartão {novo.nome} {'atualizado' if c else 'criado'}")

        self._page.show_dialog(
            janela_dialogo(
                modal=True,
                title=ft.Text("Editar cartão" if c else "Novo cartão"),
                content=ft.Container(
                    ft.Column(
                        [
                            ft.Text("As compras no crédito entram na fatura pelo dia de fechamento. O pagamento da fatura sai da sua conta.", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Row([nome]),
                            par(fechamento, vencimento),
                            ft.Row([limite]),
                        ],
                        tight=True,
                        spacing=14,
                    ),
                    width=460,
                ),
                actions=[ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()), ft.FilledButton("Salvar", on_click=salvar)],
            )
        )
