import sqlite3
from datetime import date

import flet as ft
import flet_charts as fc

from oinc.erros import ErroValidacao
from oinc.modelos import METODOS, ContaFixa
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc import preferencias
from oinc.servicos.previsao import ENTRADAS, TIPOS_AJUSTE, Ajuste, base_mensal, projetar
from oinc.telas.componentes import avisar, bolinha, cartao, confirmar, titulo, vazio, estilo_tooltip, tooltip_barras, tooltip_linhas
from oinc.telas.tema import COR_DESPESA, COR_RECEITA, FONTE_BOLD, FONTE_SEMI
from oinc.util import MESES, formatar, para_centavos, somar_meses

SEM_METODO = "nenhum"


def subtitulo(texto: str) -> ft.Text:
    return ft.Text(texto, size=16, font_family=FONTE_BOLD)


class TelaPlanejamento(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, spacing=14, scroll=ft.ScrollMode.AUTO)
        self._page = page
        self.con = con
        self.fixas_repo = RepositorioContasFixas(con)
        self.ajustes: list[Ajuste] = []
        self.horizonte = ft.SegmentedButton(
            segments=[
                ft.Segment("3", label=ft.Text("3 meses")),
                ft.Segment("6", label=ft.Text("6 meses")),
                ft.Segment("12", label=ft.Text("12 meses")),
            ],
            selected=["6"],
            on_change=lambda _: self.atualizar(),
        )
        self.cofrinhos = ft.Switch(label="Somar o dinheiro dos cofrinhos", value=True, on_change=lambda _: self.atualizar())
        self.extras = ft.Switch(label="Contar entradas extras", value=False, on_change=lambda _: self.atualizar())
        self.renda = ft.TextField(
            label="Salário por mês",
            prefix=ft.Text("R$ "),
            width=220,
            dense=True,
            on_submit=self.salvar_renda,
            on_blur=self.salvar_renda,
        )
        self.ajuda_renda = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.numeros = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.escolha_mes = ft.Row(spacing=6, wrap=True, run_spacing=6)
        self.detalhe = ft.Column(spacing=4)
        self.mes_detalhe = 0
        self.previstos = []
        self.grafico = ft.Container(height=220)
        self.legenda = ft.Row(spacing=16, wrap=True)
        self.frase = ft.Text(size=15, font_family=FONTE_SEMI)
        self.tabela = ft.Column(spacing=0)
        self.lista_ajustes = ft.Row(wrap=True, spacing=8, run_spacing=8)
        self.lista_fixas = ft.Column(spacing=0)
        self.total_fixas = ft.Text(color=ft.Colors.ON_SURFACE_VARIANT)
        self.explicacao = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        self.controls = [
            ft.Row(
                [
                    titulo("Planejamento"),
                    ft.FilledButton("Simular", icon=ft.Icons.SCIENCE_ROUNDED, on_click=lambda _: self.novo_ajuste()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            cartao(
                ft.Column(
                    [
                        ft.Row([subtitulo("Previsão do seu dinheiro"), self.horizonte], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True),
                        self.numeros,
                        self.frase,
                        self.grafico,
                        self.legenda,
                        ft.Divider(height=8),
                        ft.Row(
                            [
                                ft.Column(
                                    [self.renda, ft.Row([self.ajuda_renda, ft.TextButton("Usar a média", on_click=self.usar_media)], spacing=4)],
                                    spacing=2,
                                ),
                                ft.Column([self.extras, self.cofrinhos], spacing=0),
                            ],
                            spacing=24,
                            wrap=True,
                            vertical_alignment=ft.CrossAxisAlignment.START,
                        ),
                        self.explicacao,
                    ],
                    spacing=10,
                )
            ),
            cartao(
                ft.Column(
                    [
                        subtitulo("Como a conta é feita"),
                        ft.Text("Escolha um mês para ver de onde vem e para onde vai o dinheiro.", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        self.escolha_mes,
                        self.detalhe,
                    ],
                    spacing=10,
                )
            ),
            cartao(
                ft.Column(
                    [
                        ft.Row(
                            [
                                subtitulo("Simulações"),
                                ft.Row(
                                    [
                                        ft.TextButton("Limpar", icon=ft.Icons.CLEAR_ALL_ROUNDED, on_click=self.limpar),
                                        ft.OutlinedButton("Adicionar", icon=ft.Icons.ADD, on_click=lambda _: self.novo_ajuste()),
                                    ],
                                    spacing=4,
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Text(
                            "Teste ideias sem mudar nada de verdade: cortar um gasto, comprar algo parcelado, ganhar um aumento. "
                            "O gráfico mostra a previsão atual e a simulada lado a lado.",
                            size=12,
                            color=ft.Colors.ON_SURFACE_VARIANT,
                        ),
                        self.lista_ajustes,
                    ],
                    spacing=8,
                )
            ),
            cartao(ft.Column([subtitulo("Mês a mês"), self.tabela], spacing=6)),
            cartao(
                ft.Column(
                    [
                        ft.Row(
                            [
                                subtitulo("Contas fixas"),
                                ft.OutlinedButton("Nova conta fixa", icon=ft.Icons.ADD, on_click=lambda _: self.formulario_fixa()),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        self.total_fixas,
                        self.lista_fixas,
                    ],
                    spacing=6,
                )
            ),
        ]

    def atualizar(self, *_):
        self.recarregar()
        self._page.update()

    def nome_categoria(self, categoria_id: str | None) -> str | None:
        categoria = RepositorioCategorias(self.con).obter(categoria_id) if categoria_id else None
        return categoria.nome if categoria else None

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

    def escolher_mes(self, indice: int) -> None:
        self.mes_detalhe = indice
        self.preencher_detalhe()
        self._page.update()

    def recarregar(self) -> None:
        meses = int(self.horizonte.selected[0])
        base = base_mensal(self.con)
        renda = self.renda_salva()
        opcoes = dict(somar_cofrinhos=bool(self.cofrinhos.value), renda=renda, contar_extras=bool(self.extras.value))
        normal = projetar(self.con, meses, **opcoes)
        simulado = projetar(self.con, meses, self.ajustes, **opcoes) if self.ajustes else None
        self.previstos = simulado or normal
        self.mes_detalhe = min(self.mes_detalhe, len(self.previstos) - 1)

        self.renda.value = formatar(renda if renda is not None else base.salario).removeprefix("R$ ")
        self.ajuda_renda.value = (
            f"Média dos últimos {base.meses} meses: {formatar(base.salario)}" if base.meses else "Ainda sem histórico de salário"
        )
        self.extras.label = f"Contar entradas extras (média de {formatar(base.extras)})"

        self.desenhar_grafico(normal, simulado)
        hoje_valor = normal[0].inicio
        fim = (simulado or normal)[-1]
        futuros = (simulado or normal)[1:]
        sobra = sum(m.entradas - m.saidas for m in futuros) // len(futuros) if futuros else 0

        def numero(rotulo, valor, cor=None, ajuda=""):
            return cartao(
                ft.Column(
                    [
                        ft.Text(rotulo, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(formatar(valor), size=20, font_family=FONTE_BOLD, color=cor),
                        ft.Text(ajuda, size=11, color=ft.Colors.ON_SURFACE_VARIANT, visible=bool(ajuda)),
                    ],
                    spacing=2,
                ),
                col={"xs": 6, "md": 3},
            )

        self.numeros.controls = [
            numero("Você tem hoje", hoje_valor, ajuda="contas e cofrinhos" if self.cofrinhos.value else "só nas contas"),
            numero(f"Fim de {MESES[normal[0].mes - 1].lower()}", (simulado or normal)[0].saldo, COR_DESPESA if (simulado or normal)[0].saldo < 0 else None),
            numero(f"Fim de {MESES[fim.mes - 1].lower()}/{str(fim.ano)[2:]}", fim.saldo, COR_DESPESA if fim.saldo < 0 else COR_RECEITA),
            numero("Sobra por mês", sobra, COR_RECEITA if sobra >= 0 else COR_DESPESA, "média dos próximos meses"),
        ]

        texto = f"Se tudo seguir como nos últimos meses, no fim de {MESES[fim.mes - 1].lower()} de {fim.ano} você terá {formatar(fim.saldo)}"
        if simulado:
            diferenca = simulado[-1].saldo - normal[-1].saldo
            texto += f" com as simulações ({formatar(diferenca, sinal=True)} do que sem elas)"
        negativo = next((m for m in (simulado or normal) if m.saldo < 0), None)
        if negativo:
            texto += f". Atenção: o dinheiro acaba em {MESES[negativo.mes - 1].lower()}"
        self.frase.value = texto + "."
        self.frase.color = COR_DESPESA if negativo else None

        if base.meses:
            self.explicacao.value = (
                f"Todo mês entram o salário e saem as contas fixas, as parcelas já lançadas e os gastos do dia a dia "
                f"(média de {formatar(base.variaveis)} nos últimos {base.meses} meses). Neste mês, só conta o que ainda falta acontecer, "
                "incluindo a fatura do cartão em aberto."
            )
        else:
            self.explicacao.value = "Ainda não há meses anteriores para tirar uma média. A previsão fica melhor conforme você registra os gastos."

        self.lista_ajustes.controls = [
            ft.Chip(
                label=ft.Text(a.texto(self.nome_categoria(a.categoria_id))),
                leading=ft.Icon(ft.Icons.SCIENCE_OUTLINED, size=16),
                on_delete=self.remover(a),
            )
            for a in self.ajustes
        ] or [ft.Text("Nenhuma simulação ainda.", size=12, color=ft.Colors.ON_SURFACE_VARIANT)]

        self.preencher_detalhe()
        self.preencher_tabela(normal, simulado)
        self.preencher_fixas()

    def preencher_detalhe(self) -> None:
        self.escolha_mes.controls = [
            ft.Chip(
                label=ft.Text("Este mês" if i == 0 else m.nome),
                selected=i == self.mes_detalhe,
                on_select=lambda e, i=i: self.escolher_mes(i),
            )
            for i, m in enumerate(self.previstos)
        ]
        m = self.previstos[self.mes_detalhe]

        def linha(rotulo, valor, entrada=None, forte=False, ajuda=""):
            cor = None if entrada is None else (COR_RECEITA if entrada else COR_DESPESA)
            texto_valor = formatar(valor) if entrada is None else formatar(valor if entrada else -valor, sinal=True)
            return ft.Container(
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(rotulo, font_family=FONTE_BOLD if forte else FONTE_SEMI),
                                ft.Text(ajuda, size=11, color=ft.Colors.ON_SURFACE_VARIANT, visible=bool(ajuda)),
                            ],
                            spacing=0,
                            expand=True,
                        ),
                        ft.Text(texto_valor, font_family=FONTE_BOLD, color=cor, size=16 if forte else 14),
                    ]
                ),
                padding=ft.Padding.symmetric(vertical=6, horizontal=4),
                border=ft.Border(bottom=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT)) if not forte else None,
            )

        ajudas = {
            "Salário": "já recebido este mês" if self.mes_detalhe == 0 and m.partes.get("Salário", 0) == 0 else "",
            "Fatura do cartão": "fatura em aberto que ainda vai ser paga",
            "Contas fixas": "as que ainda não foram marcadas como pagas" if self.mes_detalhe == 0 else "todas as contas fixas ativas",
            "Parcelas": "parcelas e lançamentos já agendados",
            "Gastos do dia a dia": "o que ainda deve sair este mês, pela média" if self.mes_detalhe == 0 else "média dos últimos meses",
            "Guardar nos cofrinhos": "o que os cofrinhos pedem para cumprir o prazo",
        }
        linhas = [linha("Começa com", m.inicio, forte=True)]
        for nome, valor in m.partes.items():
            if valor or nome == "Salário":
                linhas.append(linha(nome, valor, nome in ENTRADAS, ajuda=ajudas.get(nome, "")))
        linhas.append(linha("Termina com", m.saldo, forte=True))
        self.detalhe.controls = linhas

    def desenhar_grafico(self, normal, simulado) -> None:
        def serie(pontos, cor, tracejado=False):
            return fc.LineChartData(
                points=[
                    fc.LineChartDataPoint(
                        i,
                        round(m.saldo / 100, 2),
                        tooltip=fc.LineChartDataPointTooltip(text=f"{m.nome}\n{formatar(m.saldo)}", text_style=estilo_tooltip()),
                    )
                    for i, m in enumerate(pontos)
                ],
                curved=True,
                prevent_curve_over_shooting=True,
                color=cor,
                stroke_width=3,
                dash_pattern=[6, 4] if tracejado else None,
                below_line_bgcolor=None if tracejado else ft.Colors.with_opacity(0.12, cor),
                point=True,
            )

        series = [serie(normal, ft.Colors.PRIMARY)]
        if simulado:
            series.append(serie(simulado, ft.Colors.SECONDARY, True))
        valores = [m.saldo / 100 for m in normal + (simulado or [])] + [0]
        minimo, maximo = min(valores), max(valores)
        folga = max((maximo - minimo) * 0.12, 1)
        rotulos = [
            fc.ChartAxisLabel(value=i, label=ft.Text(m.nome, size=11, color=ft.Colors.ON_SURFACE_VARIANT))
            for i, m in enumerate(normal)
            if len(normal) <= 7 or i % 2 == 0
        ]
        self.grafico.content = fc.LineChart(
            data_series=series,
            min_y=minimo - folga,
            max_y=maximo + folga,
            left_axis=fc.ChartAxis(show_labels=False, label_size=0),
            bottom_axis=fc.ChartAxis(labels=rotulos, label_size=26),
            horizontal_grid_lines=fc.ChartGridLines(color=ft.Colors.OUTLINE_VARIANT, width=1, dash_pattern=[3, 3]),
            vertical_grid_lines=None,
            baseline_y=0,
            tooltip=tooltip_linhas(),
            interactive=True,
            expand=True,
        )

        def item(cor, texto):
            return ft.Row([ft.Container(width=14, height=4, bgcolor=cor, border_radius=2), ft.Text(texto, size=12)], spacing=6)

        self.legenda.controls = [item(ft.Colors.PRIMARY, "Previsão atual")]
        if simulado:
            self.legenda.controls.append(item(ft.Colors.SECONDARY, "Com as simulações"))

    def preencher_tabela(self, normal, simulado) -> None:
        cabecalho = ft.Row(
            [
                ft.Text("Mês", width=90, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                ft.Text("Entra", expand=True, size=12, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.RIGHT),
                ft.Text("Sai", expand=True, size=12, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.RIGHT),
                ft.Text("Saldo no fim", expand=True, size=12, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.RIGHT),
            ]
            + (
                [ft.Text("Simulado", expand=True, size=12, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.RIGHT)]
                if simulado
                else []
            )
        )
        linhas = [cabecalho, ft.Divider(height=1)]
        for i, m in enumerate(normal):
            detalhes = "\n".join(f"{k}: {formatar(v)}" for k, v in m.partes.items() if v)
            celulas = [
                ft.Text(("Este mês" if i == 0 else m.nome), width=90, font_family=FONTE_SEMI),
                ft.Text(formatar(m.entradas), expand=True, color=COR_RECEITA, text_align=ft.TextAlign.RIGHT),
                ft.Text(formatar(m.saidas), expand=True, color=COR_DESPESA, text_align=ft.TextAlign.RIGHT),
                ft.Text(
                    formatar(m.saldo),
                    expand=True,
                    font_family=FONTE_BOLD,
                    color=COR_DESPESA if m.saldo < 0 else None,
                    text_align=ft.TextAlign.RIGHT,
                ),
            ]
            if simulado:
                s = simulado[i]
                celulas.append(
                    ft.Text(
                        formatar(s.saldo),
                        expand=True,
                        font_family=FONTE_BOLD,
                        color=COR_DESPESA if s.saldo < 0 else ft.Colors.SECONDARY,
                        text_align=ft.TextAlign.RIGHT,
                    )
                )
            linhas.append(ft.Container(ft.Row(celulas), padding=ft.Padding.symmetric(vertical=8), tooltip=detalhes))
        self.tabela.controls = linhas

    def remover(self, ajuste: Ajuste):
        def acao(_):
            self.ajustes.remove(ajuste)
            self.atualizar()

        return acao

    def limpar(self, _):
        self.ajustes.clear()
        self.atualizar()

    def novo_ajuste(self) -> None:
        categorias = [c for c in RepositorioCategorias(self.con).listar_por_tipo("despesa") if c.pai_id is None]
        base = base_mensal(self.con)
        tipo = ft.Dropdown(
            label="O que você quer testar?",
            options=[ft.DropdownOption(key=k, text=v) for k, v in TIPOS_AJUSTE.items()],
            value="corte",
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
                ft.DropdownOption(
                    key=str(i),
                    text=f"{MESES[somar_meses(hoje.year, hoje.month, i)[1] - 1]} de {somar_meses(hoje.year, hoje.month, i)[0]}",
                )
                for i in range(1, 13)
            ],
            value="1",
            expand=True,
        )
        linha_categoria = ft.Column([ft.Row([categoria]), ft.Row([ft.Text("Cortar"), percentual]), info], spacing=6)
        linha_valor = ft.Row([valor, parcelas])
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
                f"Você gasta em média {formatar(media)} por mês nessa categoria. Cortando {int(percentual.value)}%, sobram {formatar(corte)} por mês."
                if media
                else "Ainda não há média de gastos nessa categoria nos últimos meses."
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
                    ajuste = Ajuste(
                        t,
                        centavos,
                        mes=int(mes.value),
                        parcelas=int(parcelas.value or 1),
                        descricao=descricao.value.strip(),
                    )
            except ValueError:
                valor.error = "Valor inválido"
                dialogo.update()
                return
            self.ajustes.append(ajuste)
            self._page.pop_dialog()
            self.atualizar()

        dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text("Nova simulação"),
            content=ft.Container(
                ft.Column([ft.Row([tipo]), linha_categoria, linha_valor, linha_descricao, linha_mes], tight=True, spacing=14),
                width=480,
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                ft.FilledButton("Simular", on_click=adicionar),
            ],
        )
        mostrar()
        self._page.show_dialog(dialogo)

    def preencher_fixas(self) -> None:
        fixas = self.fixas_repo.listar()
        ativas = [f for f in fixas if f.ativa]
        self.total_fixas.value = (
            f"{len(ativas)} conta(s) ativa(s), {formatar(sum(f.valor for f in ativas))} por mês. "
            "Elas aparecem no Início para você marcar quando pagar."
            if fixas
            else "Cadastre o que se repete todo mês: aluguel, faculdade, internet, assinaturas."
        )
        categorias = {c.id: c for c in RepositorioCategorias(self.con).listar()}

        def linha(f: ContaFixa):
            categoria = categorias.get(f.categoria_id)
            hoje = date.today()
            numero = f.parcela(hoje.year, hoje.month)
            detalhe = [
                "Sem dia certo" if f.dia_flexivel else f"Dia {f.dia}",
                f"Parcela {numero} de {f.parcela_total}" if numero else "",
                "Valor varia" if f.valor_variavel else "",
                categoria.nome if categoria else "",
                METODOS.get(f.metodo or "", ""),
            ]
            if numero and numero > f.parcela_total:
                detalhe.append("Terminou")
            if not f.ativa:
                detalhe.append("Pausada")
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
                                ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _: self.formulario_fixa(f)),
                                ft.PopupMenuItem(
                                    content="Retomar" if not f.ativa else "Pausar",
                                    icon=ft.Icons.PLAY_ARROW_ROUNDED if not f.ativa else ft.Icons.PAUSE_ROUNDED,
                                    on_click=lambda _: self.alternar(f),
                                ),
                                ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _: self.excluir_fixa(f)),
                            ]
                        ),
                    ],
                    spacing=12,
                ),
                padding=ft.Padding.symmetric(vertical=4),
            )

        self.lista_fixas.controls = [linha(f) for f in fixas] or [vazio("Nenhuma conta fixa ainda")]

    def alternar(self, fixa: ContaFixa) -> None:
        fixa.ativa = 0 if fixa.ativa else 1
        self.fixas_repo.salvar(fixa)
        self.atualizar()

    def excluir_fixa(self, fixa: ContaFixa) -> None:
        def executar():
            self.fixas_repo.excluir(fixa.id)
            self.atualizar()

        confirmar(
            self._page,
            "Excluir conta fixa",
            f"Deseja excluir {fixa.descricao}? Os pagamentos já registrados continuam nos lançamentos.",
            executar,
        )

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
        variavel = ft.Checkbox(label="O valor muda um pouco todo mês", value=bool(fixa.valor_variavel) if fixa else False)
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

        def mudar_parcelado(_):
            linha_parcelas.visible = parcelado.value
            dialogo.update()

        parcelado.on_change = mudar_parcelado
        opcoes = []
        for pai, filhas in arvore:
            opcoes.append(ft.DropdownOption(key=pai.id, text=pai.nome))
            opcoes += [ft.DropdownOption(key=f.id, text=f"{pai.nome} / {f.nome}") for f in filhas]
        categoria = ft.Dropdown(label="Categoria", options=opcoes, value=fixa.categoria_id if fixa else None, enable_filter=True, editable=True, expand=True)
        conta = ft.Dropdown(
            label="Conta",
            options=[ft.DropdownOption(key=c.id, text=c.nome) for c in contas],
            value=fixa.conta_id if fixa else contas[0].id,
            expand=True,
        )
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
                    numero, parcela_total = int(atual.value), int(total.value)
                except ValueError:
                    total.error = "Informe as parcelas"
                    dialogo.update()
                    return
                inicio_ano, inicio_mes = somar_meses(hoje.year, hoje.month, -(numero - 1))
                inicio = f"{inicio_ano:04d}-{inicio_mes:02d}"
            nova = ContaFixa(
                descricao=descricao.value,
                valor=centavos,
                dia=int(dia.value or 1) if not sem_dia.value else int(dia.value or 1),
                categoria_id=categoria.value,
                conta_id=conta.value,
                metodo=None if metodo.value == SEM_METODO else metodo.value,
                ativa=fixa.ativa if fixa else 1,
                parcela_total=parcela_total,
                inicio=inicio,
                dia_flexivel=1 if sem_dia.value else 0,
                valor_variavel=1 if variavel.value else 0,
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

        dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar conta fixa" if fixa else "Nova conta fixa"),
            content=ft.Container(
                ft.Column(
                    [
                        ft.Row([descricao]),
                        ft.Row([valor, dia]),
                        ft.Row([sem_dia, variavel], wrap=True),
                        parcelado,
                        linha_parcelas,
                        ft.Row([categoria]),
                        ft.Row([conta, metodo]),
                    ],
                    tight=True,
                    spacing=14,
                ),
                width=480,
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                ft.FilledButton("Salvar", on_click=salvar),
            ],
        )
        self._page.show_dialog(dialogo)
