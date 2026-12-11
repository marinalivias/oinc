import sqlite3
from datetime import date

import flet as ft
import flet_charts as fc

from oinc import preferencias
from oinc.erros import ErroValidacao
from oinc.modelos import METODOS, ContaFixa
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.servicos.planos import (
    Cenario,
    Meta,
    avaliar_meta,
    cenarios,
    excluir_plano,
    meses_ate,
    metas,
    nome_mes_futuro,
    orcamento_mes,
    posso_comprar,
    salvar_cenario,
    salvar_meta,
)
from oinc.servicos.previsao import ENTRADAS, TIPOS_AJUSTE, Ajuste, base_mensal, projetar
from oinc.telas.componentes import (
    janela_dialogo,
    par,
    compacto,
    ComoFunciona,
    Oculto,
    linha_clicavel,
    avisar,
    bolinha,
    cartao,
    confirmar,
    estilo_filtro,
    estilo_segmentos,
    estilo_tooltip,
    linha_filtros,
    segmento,
    titulo,
    tooltip_linhas,
    vazio,
)
from oinc.telas.tema import COR_DESPESA, COR_RECEITA, FONTE_BLACK, FONTE_BOLD, FONTE_SEMI
from oinc.util import MESES, formatar, para_centavos, somar_meses

SEM_METODO = "nenhum"
CORES_CENARIO = [ft.Colors.SECONDARY, ft.Colors.TERTIARY, "#7DB4E6"]
ABAS = [("previsao", "Previsão"), ("simular", "Simular"), ("metas", "Metas"), ("orcamento", "Orçamento"), ("fixas", "Contas fixas")]


def subtitulo(texto: str) -> ft.Text:
    return ft.Text(texto, size=16, font_family=FONTE_BOLD)


def opcoes_meses(quantos: int = 24, desde: int = 1) -> list[ft.DropdownOption]:
    hoje = date.today()
    opcoes = []
    for i in range(desde, desde + quantos):
        ano, mes = somar_meses(hoje.year, hoje.month, i)
        opcoes.append(ft.DropdownOption(key=f"{ano:04d}-{mes:02d}", text=f"{MESES[mes - 1]} de {ano}"))
    return opcoes


def grafico_saldo(series: list[tuple[str, list, str, bool]], altura: int = 260) -> ft.Control:
    base = series[0][1]
    valores = [m.saldo / 100 for _, pontos, _, _ in series for m in pontos] + [0]
    minimo, maximo = min(valores), max(valores)
    folga = max((maximo - minimo) * 0.12, 1)
    passo = max(1, -(-len(base) // (4 if compacto() else 7)))

    def linha(nome, pontos, cor, tracejado):
        return fc.LineChartData(
            points=[
                fc.LineChartDataPoint(
                    i,
                    round(m.saldo / 100, 2),
                    tooltip=fc.LineChartDataPointTooltip(text=f"{nome}\n{m.nome}: {formatar(m.saldo)}", text_style=estilo_tooltip()),
                )
                for i, m in enumerate(pontos)
            ],
            curved=True,
            prevent_curve_over_shooting=True,
            color=cor,
            stroke_width=3,
            dash_pattern=[7, 5] if tracejado else None,
            below_line_bgcolor=None if tracejado else ft.Colors.with_opacity(0.1, cor),
            point=len(pontos) <= 13,
        )

    intervalo = max((maximo - minimo + 2 * folga) / 4, 1)
    grafico = fc.LineChart(
        data_series=[linha(*s) for s in series],
        min_y=minimo - folga,
        max_y=maximo + folga,
        left_axis=fc.ChartAxis(show_labels=False, label_size=0),
        bottom_axis=fc.ChartAxis(
            labels=[
                fc.ChartAxisLabel(value=i, label=ft.Text("Hoje" if i == 0 else m.nome, size=13, color=ft.Colors.ON_SURFACE_VARIANT))
                for i, m in enumerate(base)
                if i % passo == 0
            ],
            label_size=30,
        ),
        horizontal_grid_lines=fc.ChartGridLines(interval=intervalo, color=ft.Colors.OUTLINE_VARIANT, width=1, dash_pattern=[3, 4]),
        vertical_grid_lines=None,
        baseline_y=0,
        tooltip=tooltip_linhas(),
        interactive=True,
        expand=True,
    )
    return ft.Container(grafico, height=altura, padding=ft.Padding.only(right=12, top=8))


def legenda(itens: list[tuple[str, str]]) -> ft.Row:
    return ft.Row(
        [
            ft.Row([ft.Container(width=16, height=4, bgcolor=cor, border_radius=2), ft.Text(texto, size=13)], spacing=6, tight=True)
            for cor, texto in itens
        ],
        spacing=18,
        wrap=True,
    )


def numero(rotulo: str, valor: int, cor=None, col=None) -> ft.Container:
    return cartao(
        ft.Column(
            [
                ft.Text(rotulo, size=12 if compacto() else 13, color=ft.Colors.ON_SURFACE_VARIANT, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Text(formatar(valor), size=17 if compacto() else 22, font_family=FONTE_BLACK, color=cor, no_wrap=True),
            ],
            spacing=2,
        ),
        height=80 if compacto() else 96,
        padding=12 if compacto() else 16,
        col=col or {"xs": 12, "sm": 4},
    )


class TelaPlanejamento(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection, abrir_extrato=None):
        super().__init__(expand=True, spacing=16, scroll=ft.ScrollMode.AUTO)
        self._page = page
        self.con = con
        self.abrir_extrato = abrir_extrato
        self.fixas_repo = RepositorioContasFixas(con)
        salvas = preferencias.ler()
        self.aba = salvas.get("plan_aba") if salvas.get("plan_aba") in dict(ABAS) else "previsao"
        self.abas = ft.SegmentedButton(
            segments=[segmento(k, v) for k, v in ABAS],
            selected=[self.aba],
            show_selected_icon=False,
            style=estilo_segmentos(),
            on_change=self.trocar_aba,
        )
        self.menu_abas = ft.Dropdown(
            options=[ft.DropdownOption(key=k, text=v) for k, v in ABAS],
            value=self.aba,
            dense=True,
            expand=True,
            on_select=self.escolher_aba,
        )
        self.horizonte = ft.SegmentedButton(
            segments=[segmento("3", "3 meses"), segmento("6", "6 meses"), segmento("12", "12 meses")],
            selected=[salvas.get("plan_horizonte") or "6"] if not salvas.get("plan_ate") else [],
            allow_empty_selection=True,
            show_selected_icon=False,
            style=estilo_segmentos(),
            on_change=self.mudar_horizonte,
        )
        self.meses_livre: int | None = None
        ate = salvas.get("plan_ate")
        if ate and meses_ate(*map(int, ate.split("-"))) > 0:
            self.meses_livre = meses_ate(*map(int, ate.split("-")))
        elif ate:
            ate = None
            self.horizonte.selected = ["6"]
        self.ate_quando = ft.Dropdown(
            options=([ft.DropdownOption(key=f"h{n}", text=f"Próximos {n} meses") for n in (3, 6, 12)] if compacto() else []) + opcoes_meses(60, 1),
            hint_text="Outro mês",
            leading_icon=ft.Icons.EVENT_ROUNDED,
            width=230,
            dense=True,
            content_padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            on_select=self.escolher_ate,
            value=ate,
            **estilo_filtro(),
        )
        if compacto():
            self.horizonte.visible = False
            self.ate_quando.width = None
            self.ate_quando.expand = True
            if not self.ate_quando.value:
                self.ate_quando.value = f"h{(self.horizonte.selected or ['6'])[0]}"
        self.cofrinhos = ft.Switch(
            label="Somar os cofrinhos",
            value=salvas.get("plan_cofrinhos", True),
            on_change=lambda e: self.lembrar("plan_cofrinhos", e.control.value),
        )
        self.extras = ft.Switch(
            label="Contar entradas extras",
            value=salvas.get("plan_extras", False),
            on_change=lambda e: self.lembrar("plan_extras", e.control.value),
        )
        self.renda = ft.TextField(
            label="Salário por mês",
            prefix=ft.Text("R$ "),
            width=220,
            dense=True,
            on_submit=self.salvar_renda,
            on_blur=self.salvar_renda,
        )
        self.ajuda_renda = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.ajustes_previsao = Oculto(ft.Column(
            [
                ft.Row(
                    [
                        ft.Column([self.renda, ft.Row([self.ajuda_renda, ft.TextButton("Usar a média", on_click=self.usar_media)], spacing=4, wrap=True, run_spacing=0)], spacing=2),
                        ft.Column([self.extras, self.cofrinhos], spacing=0),
                    ],
                    spacing=24,
                    wrap=True,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
            ],
            spacing=8,
        ), "Ajustar a previsão")
        self.mostrar_cenarios: set[str] = set()
        self.compra_valor = ft.TextField(label="Valor", prefix=ft.Text("R$ "), expand=True, on_submit=self.calcular_compra)
        self.compra_parcelas = ft.TextField(
            label="Parcelas", value="1", width=110, input_filter=ft.NumbersOnlyInputFilter(), on_submit=self.calcular_compra
        )
        self.compra_resposta = ft.Container(visible=False)
        self.corpo = ft.Column(spacing=16)
        self.controls = [
            titulo("Planejamento"),
            ft.Row([self.menu_abas]) if compacto() else ft.Row([self.abas], scroll=ft.ScrollMode.AUTO),
            self.corpo,
        ]

    def lembrar(self, chave: str, valor) -> None:
        preferencias.salvar(chave, valor)
        self.atualizar()

    def mudar_horizonte(self, _):
        if not self.horizonte.selected:
            self.horizonte.selected = ["6"]
        self.meses_livre = None
        self.ate_quando.value = None
        preferencias.salvar("plan_ate", None)
        self.lembrar("plan_horizonte", self.horizonte.selected[0])

    def escolher_ate(self, _):
        if not self.ate_quando.value:
            return
        if self.ate_quando.value.startswith("h"):
            self.horizonte.selected = [self.ate_quando.value[1:]]
            self.meses_livre = None
            preferencias.salvar("plan_ate", None)
            self.lembrar("plan_horizonte", self.horizonte.selected[0])
            return
        ano, mes = map(int, self.ate_quando.value.split("-"))
        self.meses_livre = meses_ate(ano, mes)
        self.horizonte.selected = []
        self.lembrar("plan_ate", self.ate_quando.value)

    def trocar_aba(self, _):
        self.aba = self.abas.selected[0]
        self.lembrar("plan_aba", self.aba)

    def escolher_aba(self, _):
        self.abas.selected = [self.menu_abas.value]
        self.trocar_aba(None)

    def abrir_aba(self, aba: str) -> None:
        self.aba = aba
        self.abas.selected = [aba]
        self.menu_abas.value = aba
        preferencias.salvar("plan_aba", aba)

    def ver_categoria(self, item) -> None:
        if self.abrir_extrato:
            hoje = date.today()
            self.abrir_extrato(ano=hoje.year, mes=hoje.month, categoria_id=item.categoria_id, rotulo=item.nome)

    def atualizar(self, *_):
        self.recarregar()
        self._page.update()

    def opcoes(self) -> dict:
        return dict(somar_cofrinhos=bool(self.cofrinhos.value), renda=self.renda_salva(), contar_extras=bool(self.extras.value))

    def renda_salva(self) -> int | None:
        valor = preferencias.ler().get("renda_mensal")
        return int(valor) if valor else None

    def salvar_renda(self, _):
        texto = (self.renda.value or "").strip()
        try:
            valor = para_centavos(texto) if texto else None
        except ValueError:
            self.renda.error = "Valor inválido"
            self.renda.update()
            return
        self.renda.error = None
        if valor != self.renda_salva():
            preferencias.salvar("renda_mensal", valor)
            self.atualizar()

    def usar_media(self, _):
        preferencias.salvar("renda_mensal", None)
        self.atualizar()

    def nome_categoria(self, categoria_id: str | None) -> str | None:
        categoria = RepositorioCategorias(self.con).obter(categoria_id) if categoria_id else None
        return categoria.nome if categoria else None

    def recarregar(self) -> None:
        montar = {
            "previsao": self.tela_previsao,
            "simular": self.tela_simular,
            "metas": self.tela_metas,
            "orcamento": self.tela_orcamento,
            "fixas": self.tela_fixas,
        }[self.aba]
        self.corpo.controls = montar()

    def tela_previsao(self) -> list[ft.Control]:
        meses = self.meses_livre or int((self.horizonte.selected or ["6"])[0])
        base = base_mensal(self.con)
        renda = self.renda_salva()
        previstos = projetar(self.con, meses, **self.opcoes())
        fim = previstos[-1]
        negativo = next((m for m in previstos if m.saldo < 0), None)
        self.renda.value = formatar(renda if renda is not None else base.salario).removeprefix("R$ ")
        self.ajuda_renda.value = f"Média dos últimos meses: {formatar(base.salario)}" if base.meses else "Ainda sem histórico de salário"
        self.extras.label = "Contar entradas extras" if compacto() else f"Contar entradas extras (média de {formatar(base.extras)})"

        if negativo:
            frase = f"Atenção: pela previsão o dinheiro acaba em {MESES[negativo.mes - 1].lower()}."
        else:
            frase = f"Se tudo seguir como nos últimos meses, você chega em {MESES[fim.mes - 1].lower()} de {fim.ano} com {formatar(fim.saldo)}."

        explicacao = (
            f"Todo mês entram o salário e saem as contas fixas, as parcelas já lançadas e os gastos do dia a dia "
            f"(média de {formatar(base.variaveis)} nos últimos {base.meses} meses). Neste mês só conta o que ainda falta acontecer, "
            "incluindo a fatura do cartão em aberto."
            if base.meses
            else "Ainda não há meses anteriores para tirar uma média. A previsão melhora conforme você registra os gastos."
        )
        return [
            ft.Row([self.ate_quando]) if compacto() else linha_filtros(self.horizonte, self.ate_quando),
            ft.ResponsiveRow(
                [
                    numero("Hoje", previstos[0].inicio),
                    numero(f"Fim de {MESES[previstos[0].mes - 1].lower()}", previstos[0].saldo, COR_DESPESA if previstos[0].saldo < 0 else None, {"xs": 6, "sm": 4}),
                    numero(f"Fim de {MESES[fim.mes - 1].lower()}" + (f" de {fim.ano}" if fim.ano != previstos[0].ano else ""), fim.saldo, COR_DESPESA if fim.saldo < 0 else COR_RECEITA, {"xs": 6, "sm": 4}),
                ],
                spacing=12,
                run_spacing=12,
            ),
            cartao(
                ft.Column(
                    [
                        ft.Text(frase, size=15, font_family=FONTE_SEMI, color=COR_DESPESA if negativo else None),
                        grafico_saldo([("Previsão", previstos, ft.Colors.PRIMARY, False)]),
                        ft.Row(
                            [self.ajustes_previsao, ComoFunciona(explicacao, "Como é calculada?")],
                            spacing=8,
                            wrap=True,
                            vertical_alignment=ft.CrossAxisAlignment.START,
                        ),
                    ],
                    spacing=12,
                )
            ),
            cartao(ft.Column([subtitulo("Mês a mês"), self.lista_meses(previstos)], spacing=4)),
        ]

    def lista_meses(self, previstos) -> ft.Column:
        def detalhe(m, indice):
            linhas = []
            for nome, valor in m.partes.items():
                if not valor:
                    continue
                entrada = nome in ENTRADAS
                linhas.append(
                    ft.Row(
                        [
                            ft.Text(nome, expand=True, color=ft.Colors.ON_SURFACE_VARIANT),
                            ft.Text(formatar(valor if entrada else -valor, sinal=True), color=COR_RECEITA if entrada else COR_DESPESA),
                        ]
                    )
                )
            return ft.Container(ft.Column(linhas, spacing=6), padding=ft.Padding.only(left=16, right=16, bottom=12))

        itens = []
        for i, m in enumerate(previstos):
            itens.append(
                ft.ExpansionTile(
                    title=ft.Text("Este mês" if i == 0 else f"{MESES[m.mes - 1]} {m.ano}", font_family=FONTE_SEMI),
                    subtitle=ft.Text(f"entra {formatar(m.entradas)}, sai {formatar(m.saidas)}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    trailing=ft.Text(formatar(m.saldo), size=15, font_family=FONTE_BOLD, color=COR_DESPESA if m.saldo < 0 else None),
                    controls=[detalhe(m, i)],
                    shape=ft.RoundedRectangleBorder(radius=12),
                    collapsed_shape=ft.RoundedRectangleBorder(radius=12),
                    tile_padding=ft.Padding.symmetric(horizontal=8),
                )
            )
        return ft.Column(itens, spacing=0)

    def tela_simular(self) -> list[ft.Control]:
        lista = cenarios(self.con)
        meses = max(6, max((a.mes + a.parcelas for c in lista for a in c.ajustes), default=0))
        meses = min(meses, 24)
        normal = projetar(self.con, meses, **self.opcoes())
        visiveis = [c for c in lista if c.id in self.mostrar_cenarios][:3]
        series = [("Sem mudanças", normal, ft.Colors.PRIMARY, False)]
        finais = []
        for cor, c in zip(CORES_CENARIO, visiveis):
            simulado = projetar(self.con, meses, c.ajustes, **self.opcoes())
            series.append((c.nome, simulado, cor, True))
            finais.append((cor, c.nome, simulado[-1].saldo - normal[-1].saldo))
        fim = normal[-1]
        resumo = [
            ft.Text(
                f"Em {MESES[fim.mes - 1].lower()} de {fim.ano}: {formatar(fim.saldo)} sem mudanças"
                + "".join(f", {nome} {formatar(dif, sinal=True)}" for _, nome, dif in finais),
                size=13,
                color=ft.Colors.ON_SURFACE_VARIANT,
            )
        ]

        compra = cartao(
            ft.Column(
                [
                    subtitulo("Posso comprar?"),
                    ft.Text("Diga o valor e em quantas vezes. O Oinc confere se o dinheiro aguenta.", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.Row([self.compra_valor, self.compra_parcelas, ft.FilledButton("Ver", on_click=self.calcular_compra)], spacing=10),
                    self.compra_resposta,
                ],
                spacing=12,
            ),
            col={"md": 5},
        )

        def linha_cenario(c: Cenario) -> ft.Control:
            marcado = c.id in self.mostrar_cenarios
            return ft.Container(
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Checkbox(value=marcado, on_change=lambda e, c=c: self.marcar_cenario(c, e.control.value)),
                                ft.Text(c.nome, font_family=FONTE_SEMI, expand=True),
                                ft.PopupMenuButton(
                                    items=[
                                        ft.PopupMenuItem(content="Adicionar mudança", icon=ft.Icons.ADD, on_click=lambda _, c=c: self.novo_ajuste(c)),
                                        ft.PopupMenuItem(content="Excluir cenário", icon=ft.Icons.DELETE, on_click=lambda _, c=c: self.excluir_cenario(c)),
                                    ]
                                ),
                            ],
                            spacing=4,
                        ),
                        ft.Row(
                            [
                                ft.Chip(
                                    label=ft.Text(a.texto(self.nome_categoria(a.categoria_id)), size=12),
                                    on_delete=lambda _, c=c, a=a: self.remover_ajuste(c, a),
                                )
                                for a in c.ajustes
                            ]
                            or [ft.Text("Sem mudanças ainda. Use o menu para adicionar.", size=12, color=ft.Colors.ON_SURFACE_VARIANT)],
                            wrap=True,
                            spacing=6,
                            run_spacing=6,
                        ),
                    ],
                    spacing=4,
                ),
                padding=ft.Padding.symmetric(vertical=6),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)),
            )

        lista_cenarios = cartao(
            ft.Column(
                [
                    ft.Row(
                        [subtitulo("Cenários"), ft.OutlinedButton("Novo cenário", icon=ft.Icons.ADD, on_click=lambda _: self.novo_cenario())],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Column([linha_cenario(c) for c in lista], spacing=0)
                    if lista
                    else ft.Text("Crie um cenário, como \"Notebook novo\", e teste mudanças sem mexer nos seus dados.", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                    ComoFunciona(
                        "Um cenário junta mudanças que você quer testar: uma compra, cortar um gasto, um aumento. "
                        "Marque até três para comparar no gráfico com a previsão sem mudanças."
                    ),
                ],
                spacing=8,
            ),
            col={"md": 7},
        )
        return [
            ft.ResponsiveRow([compra, lista_cenarios], spacing=12, run_spacing=12, vertical_alignment=ft.CrossAxisAlignment.START),
            cartao(
                ft.Column(
                    [subtitulo("Comparando"), grafico_saldo(series), legenda([(s[2], s[0]) for s in series]), *resumo],
                    spacing=10,
                )
            ),
        ]

    def calcular_compra(self, _):
        try:
            valor = para_centavos(self.compra_valor.value or "")
            parcelas = max(int(self.compra_parcelas.value or 1), 1)
        except ValueError:
            self.compra_valor.error = "Valor inválido"
            self._page.update()
            return
        self.compra_valor.error = None
        resposta = posso_comprar(self.con, valor, parcelas, **self.opcoes())
        if resposta.agora_ok:
            icone, cor = ft.Icons.CHECK_CIRCLE_ROUNDED, COR_RECEITA
            texto = f"Dá para comprar. O menor saldo fica em {formatar(resposta.menor_saldo)}, em {resposta.mes_menor}."
        elif resposta.melhor_inicio:
            icone, cor = ft.Icons.SCHEDULE_ROUNDED, ft.Colors.TERTIARY
            texto = f"Agora aperta: o saldo fica negativo em {resposta.mes_menor}. Começando em {nome_mes_futuro(resposta.melhor_inicio)} dá."
        else:
            icone, cor = ft.Icons.ERROR_ROUNDED, COR_DESPESA
            texto = f"Não cabe nos próximos meses: o saldo chega a {formatar(resposta.menor_saldo)} em {resposta.mes_menor}."
        self.compra_resposta.content = ft.Row([ft.Icon(icone, color=cor), ft.Text(texto, expand=True, font_family=FONTE_SEMI)], spacing=10)
        self.compra_resposta.visible = True
        self._page.update()

    def marcar_cenario(self, cenario: Cenario, marcado: bool) -> None:
        if marcado:
            self.mostrar_cenarios.add(cenario.id)
        else:
            self.mostrar_cenarios.discard(cenario.id)
        self.atualizar()

    def novo_cenario(self) -> None:
        nome = ft.TextField(label="Nome do cenário", hint_text="Ex.: Notebook novo", autofocus=True)

        def criar(_):
            try:
                cenario = salvar_cenario(self.con, Cenario(nome.value or ""))
            except ErroValidacao as erro:
                nome.error = str(erro)
                dialogo.update()
                return
            self.mostrar_cenarios.add(cenario.id)
            self._page.pop_dialog()
            avisar(self._page, f"Cenário {cenario.nome} criado")
            self.novo_ajuste(cenario)

        nome.on_submit = criar
        dialogo = janela_dialogo(
            modal=True,
            title=ft.Text("Novo cenário"),
            content=ft.Container(nome, width=400),
            actions=[ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()), ft.FilledButton("Criar", on_click=criar)],
        )
        self._page.show_dialog(dialogo)

    def excluir_cenario(self, cenario: Cenario) -> None:
        def executar():
            excluir_plano(self.con, cenario.id)
            self.mostrar_cenarios.discard(cenario.id)
            self.atualizar()
            avisar(self._page, f"Cenário {cenario.nome} excluído")

        confirmar(self._page, "Excluir cenário", f"Deseja excluir o cenário {cenario.nome}?", executar)

    def remover_ajuste(self, cenario: Cenario, ajuste: Ajuste) -> None:
        cenario.ajustes = [a for a in cenario.ajustes if a is not ajuste]
        salvar_cenario(self.con, cenario)
        self.atualizar()
        avisar(self._page, "Item removido do cenário")

    def novo_ajuste(self, cenario: Cenario) -> None:
        categorias = [c for c in RepositorioCategorias(self.con).listar_por_tipo("despesa") if c.pai_id is None]
        base = base_mensal(self.con)
        tipo = ft.Dropdown(
            label="O que você quer testar?",
            options=[ft.DropdownOption(key=k, text=v) for k, v in TIPOS_AJUSTE.items()],
            value="parcelado",
            expand=True,
        )
        categoria = ft.Dropdown(
            label="Categoria",
            options=[ft.DropdownOption(key=c.id, text=c.nome) for c in categorias],
            value=max(categorias, key=lambda c: base.por_categoria.get(c.id, 0)).id if categorias else None,
            expand=True,
        )
        info = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        percentual = ft.Slider(min=5, max=100, divisions=19, value=30, label="{value}%", expand=True)
        valor = ft.TextField(label="Valor", prefix=ft.Text("R$ "), expand=True)
        descricao = ft.TextField(label="O que é (opcional)", expand=True)
        parcelas = ft.TextField(label="Parcelas", value="10", input_filter=ft.NumbersOnlyInputFilter(), width=110)
        hoje = date.today()
        mes = ft.Dropdown(
            label="A partir de",
            options=[
                ft.DropdownOption(key=str(i), text=f"{MESES[somar_meses(hoje.year, hoje.month, i)[1] - 1]} de {somar_meses(hoje.year, hoje.month, i)[0]}")
                for i in range(1, 13)
            ],
            value="1",
            expand=True,
        )
        linha_categoria = ft.Column([ft.Row([categoria]), ft.Row([ft.Text("Cortar"), percentual]), info], spacing=6)
        linha_valor = par(valor, parcelas)
        linha_descricao = ft.Row([descricao])
        linha_mes = ft.Row([mes])

        def mostrar(_=None):
            t = tipo.value
            linha_categoria.visible = t == "corte"
            linha_valor.visible = t != "corte"
            parcelas.visible = t == "parcelado"
            linha_descricao.visible = t in ("gasto", "parcelado", "fixa")
            linha_mes.visible = t != "corte"
            valor.label = {"renda": "Quanto a mais por mês (use - para menos)", "fixa": "Valor por mês"}.get(t, "Valor")
            media = base.por_categoria.get(categoria.value, 0)
            corte = media * int(percentual.value) // 100
            info.value = (
                f"Você gasta em média {formatar(media)} por mês nessa categoria. Cortando {int(percentual.value)}%, sobram {formatar(corte)}."
                if media
                else "Ainda não há média de gastos nessa categoria."
            )
            if dialogo.open:
                dialogo.update()

        tipo.on_select = mostrar
        categoria.on_select = mostrar
        percentual.on_change = mostrar

        def adicionar(_):
            t = tipo.value
            try:
                if t == "corte":
                    ajuste = Ajuste("corte", int(percentual.value), categoria_id=categoria.value)
                else:
                    texto = (valor.value or "").strip()
                    negativo = texto.startswith("-")
                    centavos = para_centavos(texto.lstrip("-"))
                    if t == "renda" and negativo:
                        centavos = -centavos
                    ajuste = Ajuste(t, centavos, mes=int(mes.value), parcelas=int(parcelas.value or 1), descricao=descricao.value.strip())
            except ValueError:
                valor.error = "Valor inválido"
                dialogo.update()
                return
            cenario.ajustes.append(ajuste)
            salvar_cenario(self.con, cenario)
            self._page.pop_dialog()
            self.atualizar()
            avisar(self._page, f"Adicionado ao cenário {cenario.nome}")

        dialogo = janela_dialogo(
            modal=True,
            title=ft.Text(f"Mudança em {cenario.nome}"),
            content=ft.Container(
                ft.Column([ft.Row([tipo]), linha_categoria, linha_valor, linha_descricao, linha_mes], tight=True, spacing=14),
                width=480,
            ),
            actions=[ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()), ft.FilledButton("Adicionar", on_click=adicionar)],
        )
        mostrar()
        self._page.show_dialog(dialogo)

    def tela_metas(self) -> list[ft.Control]:
        lista = metas(self.con)
        horizonte = max([6] + [meses_ate(m.ano, m.mes) for m in lista])
        previstos = projetar(self.con, min(horizonte, 60), **self.opcoes())

        def cartao_meta(meta: Meta) -> ft.Container:
            s = avaliar_meta(meta, previstos)
            prazo = f"até {MESES[meta.mes - 1].lower()} de {meta.ano}"
            if s.chega:
                status, cor = f"Pela previsão você chega lá com {formatar(s.previsto)}.", COR_RECEITA
            elif s.previsto is None:
                status, cor = "Prazo longe demais para prever.", ft.Colors.ON_SURFACE_VARIANT
            else:
                status, cor = f"Faltam {formatar(s.falta)}. Guarde {formatar(s.por_mes)} a mais por mês.", COR_DESPESA
            return cartao(
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Icon(ft.Icons.FLAG_ROUNDED, color=ft.Colors.PRIMARY),
                                ft.Column(
                                    [ft.Text(meta.nome, size=16, font_family=FONTE_BOLD), ft.Text(f"{formatar(meta.valor)} {prazo}", size=13, color=ft.Colors.ON_SURFACE_VARIANT)],
                                    spacing=0,
                                    expand=True,
                                ),
                                ft.PopupMenuButton(
                                    items=[
                                        ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _, m=meta: self.formulario_meta(m)),
                                        ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _, m=meta: self.excluir_meta(m)),
                                    ]
                                ),
                            ],
                            spacing=12,
                        ),
                        ft.ProgressBar(value=s.progresso, bar_height=10, border_radius=6, color=cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST),
                        ft.Text(f"Hoje você tem {formatar(s.hoje)}. {status}", size=13, color=cor if not s.chega else None),
                    ],
                    spacing=10,
                ),
                col={"md": 6},
            )

        return [
            ft.Row(
                [
                    ft.Text("Quanto você quer ter, e até quando.", color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.FilledButton("Nova meta", icon=ft.Icons.ADD, on_click=lambda _: self.formulario_meta()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.ResponsiveRow([cartao_meta(m) for m in lista], spacing=12, run_spacing=12)
            if lista
            else cartao(vazio("Nenhuma meta ainda", "Ex.: ter R$ 5.000 até julho. O Oinc mostra se a previsão chega lá e quanto guardar por mês.")),
        ]

    def formulario_meta(self, meta: Meta | None = None) -> None:
        nome = ft.TextField(label="Nome", hint_text="Ex.: Reserva", value=meta.nome if meta else "", autofocus=True)
        valor = ft.TextField(label="Quanto quer ter", prefix=ft.Text("R$ "), value=formatar(meta.valor).removeprefix("R$ ") if meta else "")
        quando = ft.Dropdown(
            label="Até quando",
            options=opcoes_meses(36, 0),
            value=f"{meta.ano:04d}-{meta.mes:02d}" if meta else opcoes_meses(1, 6)[0].key,
        )

        def salvar(_):
            try:
                ano, mes = map(int, quando.value.split("-"))
                salvar_meta(self.con, Meta(nome.value or "", para_centavos(valor.value or ""), ano, mes, meta.id if meta else None))
            except ValueError as erro:
                avisar(self._page, str(erro) if isinstance(erro, ErroValidacao) else "Confira o valor.", erro=True)
                return
            self._page.pop_dialog()
            self.atualizar()
            avisar(self._page, f"Meta {nome.value} {'atualizada' if meta else 'criada'}")

        self._page.show_dialog(
            janela_dialogo(
                modal=True,
                title=ft.Text("Editar meta" if meta else "Nova meta"),
                content=ft.Container(ft.Column([nome, valor, quando], tight=True, spacing=14), width=400),
                actions=[ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()), ft.FilledButton("Salvar", on_click=salvar)],
            )
        )

    def excluir_meta(self, meta: Meta) -> None:
        def executar():
            excluir_plano(self.con, meta.id)
            self.atualizar()
            avisar(self._page, f"Meta {meta.nome} excluída")

        confirmar(self._page, "Excluir meta", f"Deseja excluir a meta {meta.nome}?", executar)

    def tela_orcamento(self) -> list[ft.Control]:
        hoje = date.today()
        itens = orcamento_mes(self.con, hoje.year, hoje.month)
        com_limite = [i for i in itens if i.limite]
        sem_limite = [i for i in itens if not i.limite]

        def barra(i) -> ft.Container:
            parte = i.parte
            cor = COR_RECEITA if parte < 0.8 else (ft.Colors.TERTIARY if parte <= 1 else COR_DESPESA)
            aviso = "passou do limite" if parte > 1 else ("quase no limite" if parte >= 0.8 else f"sobram {formatar(i.limite - i.gasto)}")
            return linha_clicavel(
                ft.Column(
                    [
                        ft.Row(
                            [
                                bolinha(i.icone, i.cor, 34),
                                ft.Column(
                                    [
                                        ft.Text(i.nome, font_family=FONTE_SEMI, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                                        ft.Text(f"{formatar(i.gasto)} de {formatar(i.limite)}", size=12, font_family=FONTE_BOLD),
                                    ],
                                    spacing=0,
                                    expand=True,
                                ),
                                ft.IconButton(ft.Icons.EDIT_OUTLINED, icon_size=18, tooltip="Mudar limite", on_click=lambda _, i=i: self.formulario_limite(i)),
                            ],
                            spacing=10,
                        ),
                        ft.ProgressBar(value=min(parte, 1), bar_height=8, border_radius=6, color=cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST),
                        ft.Text(aviso, size=12, color=cor if parte >= 0.8 else ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=6,
                ),
                lambda i=i: self.ver_categoria(i),
                f"Ver gastos em {i.nome}",
            )

        def sugestao(i) -> ft.Control:
            return linha_clicavel(ft.Row(
                [
                    bolinha(i.icone, i.cor, 30),
                    ft.Column(
                        [
                            ft.Text(i.nome, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text(f"média {formatar(i.media)}" if i.media else f"{formatar(i.gasto)} este mês", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    ft.IconButton(ft.Icons.FLAG_OUTLINED, tooltip="Definir limite", on_click=lambda _, i=i: self.formulario_limite(i))
                    if compacto()
                    else ft.TextButton("Definir limite", on_click=lambda _, i=i: self.formulario_limite(i)),
                ],
                spacing=10,
            ), lambda i=i: self.ver_categoria(i), f"Ver gastos em {i.nome}")

        total_limite = sum(i.limite for i in com_limite)
        total_gasto = sum(i.gasto for i in com_limite)
        return [
            cartao(
                ft.Column(
                    [
                        ft.Row(
                            [subtitulo(f"Limites de {MESES[hoje.month - 1].lower()}"), ft.Text(f"{formatar(total_gasto)} de {formatar(total_limite)}", font_family=FONTE_BOLD)]
                            if com_limite
                            else [subtitulo(f"Limites de {MESES[hoje.month - 1].lower()}")],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            wrap=True,
                            run_spacing=2,
                        ),
                        ft.Column([barra(i) for i in com_limite], spacing=6)
                        if com_limite
                        else ft.Text("Defina quanto quer gastar por mês em cada categoria e acompanhe aqui.", color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=6,
                )
            ),
            cartao(
                ft.Column([subtitulo("Sem limite"), ft.Column([sugestao(i) for i in sem_limite], spacing=4)], spacing=8),
                visible=bool(sem_limite),
            ),
        ]

    def formulario_limite(self, item) -> None:
        repo = RepositorioCategorias(self.con)
        categoria = repo.obter(item.categoria_id)
        sugerido = item.limite or item.media or item.gasto
        campo = ft.TextField(
            label="Limite por mês",
            prefix=ft.Text("R$ "),
            value=formatar(sugerido).removeprefix("R$ ") if sugerido else "",
            helper_text=f"Sua média é {formatar(item.media)}" if item.media else None,
            autofocus=True,
        )

        def salvar(limite):
            categoria.limite = limite
            repo.salvar(categoria)
            self._page.pop_dialog()
            self.atualizar()
            avisar(self._page, f"Limite de {categoria.nome}: {formatar(limite)}" if limite else f"Limite de {categoria.nome} removido")

        def confirmar_valor(_):
            try:
                salvar(para_centavos(campo.value or ""))
            except ValueError:
                campo.error = "Valor inválido"
                campo.update()

        campo.on_submit = confirmar_valor
        acoes = [ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog())]
        if item.limite:
            acoes.insert(0, ft.TextButton("Tirar limite", on_click=lambda _: salvar(None)))
        acoes.append(ft.FilledButton("Salvar", on_click=confirmar_valor))
        self._page.show_dialog(
            janela_dialogo(modal=True, title=ft.Text(f"Limite de {item.nome}"), content=ft.Container(campo, width=360), actions=acoes)
        )

    def tela_fixas(self) -> list[ft.Control]:
        fixas = self.fixas_repo.listar()
        ativas = [f for f in fixas if f.ativa]
        hoje = date.today()
        categorias = {c.id: c for c in RepositorioCategorias(self.con).listar()}

        def linha(f: ContaFixa):
            categoria = categorias.get(f.categoria_id)
            numero_parcela = f.parcela(hoje.year, hoje.month)
            detalhe = [
                "sem dia certo" if f.dia_flexivel else f"dia {f.dia}",
                f"parcela {numero_parcela} de {f.parcela_total}" if numero_parcela and numero_parcela <= f.parcela_total else "",
                "terminou" if numero_parcela and numero_parcela > f.parcela_total else "",
                "pausada" if not f.ativa else "",
            ]
            if f.reajuste_valor and f.reajuste_inicio and not f.reajustada(hoje.year, hoje.month):
                ano, mes = map(int, f.reajuste_inicio.split("-"))
                detalhe.append(f"vai para {formatar(f.reajuste_valor)} em {MESES[mes - 1][:3].lower()}/{str(ano)[2:]}")
            return ft.Container(
                ft.Row(
                    [
                        bolinha(categoria.icone if categoria else None, categoria.cor if categoria else ft.Colors.OUTLINE, 36),
                        ft.Column(
                            [
                                ft.Text(f.descricao, font_family=FONTE_SEMI, color=None if f.ativa else ft.Colors.ON_SURFACE_VARIANT),
                                ft.Text(", ".join(d for d in detalhe if d), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                            ],
                            spacing=0,
                            expand=True,
                        ),
                        ft.Text(formatar(self.fixas_repo.valor_estimado(f)), font_family=FONTE_BOLD),
                        ft.PopupMenuButton(
                            items=[
                                ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _, f=f: self.formulario_fixa(f)),
                                ft.PopupMenuItem(
                                    content="Retomar" if not f.ativa else "Pausar",
                                    icon=ft.Icons.PLAY_ARROW_ROUNDED if not f.ativa else ft.Icons.PAUSE_ROUNDED,
                                    on_click=lambda _, f=f: self.alternar(f),
                                ),
                                ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _, f=f: self.excluir_fixa(f)),
                            ]
                        ),
                    ],
                    spacing=12,
                ),
                padding=ft.Padding.symmetric(vertical=6),
            )

        return [
            ft.Row(
                [
                    ft.Text(f"{len(ativas)} ativas, {formatar(sum(self.fixas_repo.valor_estimado(f) for f in ativas))} por mês", color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.FilledButton("Nova conta fixa", icon=ft.Icons.ADD, on_click=lambda _: self.formulario_fixa()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                wrap=compacto(),
                run_spacing=10,
            ),
            cartao(
                ft.Column([linha(f) for f in fixas], spacing=0)
                if fixas
                else vazio("Nenhuma conta fixa ainda", "Aluguel, faculdade, internet, assinaturas: o que se repete todo mês.")
            ),
        ]

    def alternar(self, fixa: ContaFixa) -> None:
        fixa.ativa = 0 if fixa.ativa else 1
        self.fixas_repo.salvar(fixa)
        self.atualizar()
        avisar(self._page, f"{fixa.descricao} {'reativada' if fixa.ativa else 'pausada'}")

    def excluir_fixa(self, fixa: ContaFixa) -> None:
        def executar():
            self.fixas_repo.excluir(fixa.id)
            self.atualizar()
            avisar(self._page, f"{fixa.descricao} excluída")

        confirmar(self._page, "Excluir conta fixa", f"Deseja excluir {fixa.descricao}? Os pagamentos já registrados continuam nos lançamentos.", executar)

    def formulario_fixa(self, fixa: ContaFixa | None = None) -> None:
        contas = RepositorioContas(self.con).listar()
        if not contas:
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        arvore = RepositorioCategorias(self.con).em_arvore("despesa")
        descricao = ft.TextField(label="Nome", value=fixa.descricao if fixa else "", autofocus=True, expand=True)
        valor = ft.TextField(label="Valor", prefix=ft.Text("R$ "), value=formatar(fixa.valor).removeprefix("R$ ") if fixa else "", expand=True)
        dia = ft.TextField(label="Dia de vencimento", value=str(fixa.dia) if fixa else "10", input_filter=ft.NumbersOnlyInputFilter(), width=160)
        sem_dia = ft.Checkbox(label="Não tem dia certo", value=bool(fixa.dia_flexivel) if fixa else False)
        variavel = ft.Checkbox(label="Valor muda todo mês", value=bool(fixa.valor_variavel) if fixa else False)
        hoje = date.today()
        parcelado = ft.Checkbox(label="É parcelado (tem fim)", value=bool(fixa and fixa.parcela_total))
        atual = ft.TextField(
            label="Parcela deste mês",
            value=str(fixa.parcela(hoje.year, hoje.month)) if fixa and fixa.parcela_total else "1",
            input_filter=ft.NumbersOnlyInputFilter(),
            expand=True,
        )
        total = ft.TextField(
            label="Total de parcelas",
            value=str(fixa.parcela_total) if fixa and fixa.parcela_total else "",
            input_filter=ft.NumbersOnlyInputFilter(),
            expand=True,
        )
        linha_parcelas = ft.Row([atual, total], visible=parcelado.value)
        reajuste = ft.Checkbox(label="Vai mudar de valor", value=bool(fixa and fixa.reajuste_valor))
        novo_valor = ft.TextField(
            label="Novo valor",
            prefix=ft.Text("R$ "),
            value=formatar(fixa.reajuste_valor).removeprefix("R$ ") if fixa and fixa.reajuste_valor else "",
            expand=True,
        )
        opcoes_reajuste = opcoes_meses(24, 0)
        a_partir = ft.Dropdown(
            label="A partir de",
            options=opcoes_reajuste,
            value=(fixa.reajuste_inicio if fixa and fixa.reajuste_inicio else opcoes_reajuste[1].key),
            expand=True,
        )
        linha_reajuste = ft.Row([novo_valor, a_partir], visible=reajuste.value)

        def mudar(_):
            linha_parcelas.visible = parcelado.value
            linha_reajuste.visible = reajuste.value
            dialogo.update()

        parcelado.on_change = mudar
        reajuste.on_change = mudar
        opcoes = []
        for pai, filhas in arvore:
            opcoes.append(ft.DropdownOption(key=pai.id, text=pai.nome))
            opcoes += [ft.DropdownOption(key=f.id, text=f"{pai.nome} / {f.nome}") for f in filhas]
        categoria = ft.Dropdown(label="Categoria", options=opcoes, value=fixa.categoria_id if fixa else None, enable_filter=True, editable=True, expand=True)
        conta = ft.Dropdown(label="Conta", options=[ft.DropdownOption(key=c.id, text=c.nome) for c in contas], value=fixa.conta_id if fixa else contas[0].id, expand=True)
        metodo = ft.Dropdown(
            label="Pagamento",
            options=[ft.DropdownOption(key=SEM_METODO, text="Não informar")] + [ft.DropdownOption(key=k, text=v) for k, v in METODOS.items()],
            value=(fixa.metodo if fixa and fixa.metodo else SEM_METODO),
            expand=True,
        )

        def salvar(_):
            try:
                centavos = para_centavos(valor.value)
            except ValueError:
                valor.error = "Valor inválido"
                dialogo.update()
                return
            parcela_total = inicio = None
            if parcelado.value:
                try:
                    numero_atual, parcela_total = int(atual.value), int(total.value)
                except ValueError:
                    total.error = "Informe as parcelas"
                    dialogo.update()
                    return
                inicio_ano, inicio_mes = somar_meses(hoje.year, hoje.month, -(numero_atual - 1))
                inicio = f"{inicio_ano:04d}-{inicio_mes:02d}"
            reajuste_valor = reajuste_inicio = None
            if reajuste.value:
                try:
                    reajuste_valor = para_centavos(novo_valor.value or "")
                except ValueError:
                    novo_valor.error = "Valor inválido"
                    dialogo.update()
                    return
                reajuste_inicio = a_partir.value
            nova = ContaFixa(
                descricao=descricao.value,
                valor=centavos,
                dia=int(dia.value or 1),
                categoria_id=categoria.value,
                conta_id=conta.value,
                metodo=None if metodo.value == SEM_METODO else metodo.value,
                ativa=fixa.ativa if fixa else 1,
                parcela_total=parcela_total,
                inicio=inicio,
                dia_flexivel=1 if sem_dia.value else 0,
                valor_variavel=1 if variavel.value else 0,
                reajuste_valor=reajuste_valor,
                reajuste_inicio=reajuste_inicio,
            )
            if fixa:
                nova.id = fixa.id
            try:
                self.fixas_repo.salvar(nova)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self._page.pop_dialog()
            self.atualizar()
            avisar(self._page, f"{nova.descricao} {'atualizada' if fixa else 'criada'}")

        dialogo = janela_dialogo(
            modal=True,
            title=ft.Text("Editar conta fixa" if fixa else "Nova conta fixa"),
            content=ft.Container(
                ft.Column(
                    [
                        ft.Row([descricao]),
                        par(valor, dia),
                        ft.Row([sem_dia, variavel], wrap=True),
                        parcelado,
                        linha_parcelas,
                        reajuste,
                        linha_reajuste,
                        ft.Row([categoria]),
                        par(conta, metodo),
                    ],
                    tight=True,
                    spacing=14,
                    scroll=ft.ScrollMode.AUTO,
                ),
                width=480,
            ),
            actions=[ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()), ft.FilledButton("Salvar", on_click=salvar)],
        )
        self._page.show_dialog(dialogo)
