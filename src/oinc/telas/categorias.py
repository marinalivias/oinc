import sqlite3
from datetime import date

import flet as ft
import flet_charts as fc

from oinc.erros import ErroValidacao
from oinc.modelos import Categoria, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.saldo import totais_categorias
from oinc.telas.componentes import (
    janela_dialogo,
    par,
    compacto,
    estilo_segmentos,
    segmento,
    estilo_tooltip,
    tooltip_barras,
    tooltip_linhas,
    CORES,
    ICONES,
    SeletorPeriodo,
    linha_filtros,
    avisar,
    bolinha,
    cartao,
    confirmar,
    realce,
    data_amigavel,
    icone,
    titulo,
    vazio,
)
from oinc.telas.movimentacoes import FormularioMovimentacao, mov_de
from oinc.telas.tema import COR_DESPESA, COR_RECEITA, FONTE_BLACK, FONTE_BOLD, FONTE_SEMI, RAIO
from oinc.util import MESES, formatar, intervalo_mes, para_centavos, somar_meses

NENHUMA = "nenhuma"


class TelaCategorias(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, spacing=14, scroll=ft.ScrollMode.AUTO)
        self._page = page
        self.con = con
        self.repo = RepositorioCategorias(con)
        self.detalhe: Categoria | None = None
        self.tipo = ft.SegmentedButton(
            segments=[
                segmento("despesa", "Gastos"),
                segmento("receita", "Entradas"),
            ],
            selected=["despesa"],
            show_selected_icon=False,
            style=estilo_segmentos(),
            on_change=lambda _: self.atualizar(),
        )
        self.seletor = SeletorPeriodo(lambda *_: self.atualizar())
        self.menu_tipo = ft.PopupMenuButton(icon=ft.Icons.SWAP_VERT_ROUNDED, tooltip="Gastos ou entradas")
        if compacto():
            self.tipo.visible = False
            self.seletor.acoes(self.menu_tipo)
        self.resumo = ft.Text(color=ft.Colors.ON_SURFACE_VARIANT)
        self.grade = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.visao_lista = [
            ft.Row(
                [
                    titulo("Categorias"),
                    ft.FilledButton("Nova categoria", icon=ft.Icons.ADD, on_click=lambda _: self.abrir_formulario()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                wrap=compacto(),
                run_spacing=10,
            ),
            linha_filtros(self.tipo, self.seletor),
            self.resumo,
            self.grade,
        ]
        self.controls = self.visao_lista

    def tipo_atual(self) -> str:
        return self.tipo.selected[0]

    def escolher_tipo(self, tipo: str) -> None:
        self.tipo.selected = [tipo]
        self.atualizar()

    def atualizar(self, *_):
        self.recarregar()
        self._page.update()

    def abrir_formulario(self, categoria: Categoria | None = None, pai_id: str | None = None) -> None:
        tipo = categoria.tipo if categoria else self.tipo_atual()
        nome = ft.TextField(label="Nome", value=categoria.nome if categoria else "", autofocus=True)
        raizes = [c for c in self.repo.listar_por_tipo(tipo) if c.pai_id is None and (not categoria or c.id != categoria.id)]
        pai = ft.Dropdown(
            label="Dentro de",
            options=[ft.DropdownOption(key=NENHUMA, text="Nenhuma (categoria principal)")]
            + [ft.DropdownOption(key=c.id, text=c.nome) for c in raizes],
            value=(categoria.pai_id if categoria else pai_id) or NENHUMA,
            expand=True,
        )
        cor_inicial = categoria.cor if categoria else "#A8A0A6"
        if pai_id and not categoria:
            cor_inicial = self.repo.obter(pai_id).cor
        opcoes_cor = dict(CORES)
        opcoes_cor.setdefault(cor_inicial, cor_inicial)
        icone_inicial = categoria.icone if categoria else "sell_rounded"
        if pai_id and not categoria:
            icone_inicial = self.repo.obter(pai_id).icone
        simbolo = ft.Dropdown(
            label="Ícone",
            options=[
                ft.DropdownOption(key=chave, text=rotulo, leading_icon=ft.Icon(icone(chave)))
                for chave, rotulo in ICONES.items()
            ],
            value=icone_inicial if icone_inicial in ICONES else "sell_rounded",
            menu_height=320,
            expand=True,
        )
        cor = ft.Dropdown(
            label="Cor",
            options=[
                ft.DropdownOption(
                    key=hexa,
                    text=nome_cor,
                    leading_icon=ft.Icon(ft.Icons.CIRCLE, color=hexa),
                )
                for hexa, nome_cor in opcoes_cor.items()
            ],
            value=cor_inicial,
            expand=True,
        )

        limite = ft.TextField(
            label="Limite por mês (opcional)",
            prefix=ft.Text("R$ "),
            value=formatar(categoria.limite).removeprefix("R$ ") if categoria and categoria.limite else "",
            helper="Avisa quando o gasto da categoria passar desse valor no mês",
            visible=tipo == "despesa",
        )

        def salvar(_):
            try:
                valor_limite = para_centavos(limite.value) if (limite.value or "").strip() else None
            except ValueError:
                limite.error = "Valor inválido"
                limite.update()
                return
            nova = Categoria(
                nome=nome.value,
                tipo=tipo,
                pai_id=None if pai.value == NENHUMA else pai.value,
                cor=cor.value,
                icone=simbolo.value,
                limite=valor_limite,
            )
            if categoria:
                nova.id = categoria.id
            try:
                self.repo.salvar(nova)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self._page.pop_dialog()
            self.atualizar()
            avisar(self._page, f"Categoria {nova.nome} {'atualizada' if categoria else 'criada'}")

        self._page.show_dialog(
            janela_dialogo(
                modal=True,
                title=ft.Text("Editar categoria" if categoria else "Nova categoria"),
                content=ft.Container(
                    ft.Column([nome, ft.Row([pai]), par(simbolo, cor), limite], tight=True, spacing=14), width=460
                ),
                actions=[
                    ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                    ft.FilledButton("Salvar", on_click=salvar),
                ],
            )
        )

    def excluir(self, categoria: Categoria) -> None:
        def executar():
            try:
                self.repo.excluir(categoria.id)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self.detalhe = None
            self.atualizar()
            avisar(self._page, f"Categoria {categoria.nome} excluída")

        confirmar(
            self._page,
            "Excluir categoria",
            f"Deseja excluir a categoria {categoria.nome}? Os lançamentos antigos continuam com ela.",
            executar,
        )

    def totais(self, ano: int, mes: int) -> dict[str, tuple[int, int]]:
        return totais_categorias(self.con, *intervalo_mes(ano, mes))

    def soma(self, totais, categoria: Categoria, filhas: list[Categoria]) -> tuple[int, int]:
        ids = [categoria.id] + [f.id for f in filhas]
        return sum(totais.get(i, (0, 0))[0] for i in ids), sum(totais.get(i, (0, 0))[1] for i in ids)

    def historico(self, categoria: Categoria, filhas: list[Categoria], meses: int = 6) -> list[tuple[int, int, int]]:
        pontos = []
        for i in range(meses - 1, -1, -1):
            ano, mes = somar_meses(self.seletor.ano, self.seletor.mes, -i)
            pontos.append((ano, mes, self.soma(self.totais(ano, mes), categoria, filhas)[0]))
        return pontos

    def cartao_categoria(self, categoria: Categoria, filhas: list[Categoria], totais) -> ft.Container:
        total, qtd = self.soma(totais, categoria, filhas)
        anteriores = [v for _, _, v in self.historico(categoria, filhas, 4)[:-1]]
        media = sum(anteriores) // len(anteriores) if anteriores else 0
        despesa = categoria.tipo == "despesa"
        acoes = [
            ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _: self.abrir_formulario(categoria)),
            ft.PopupMenuItem(content="Nova subcategoria", icon=ft.Icons.ADD, on_click=lambda _: self.abrir_formulario(pai_id=categoria.id)),
            ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _: self.excluir(categoria)),
        ]
        linhas = [
            ft.Row(
                [
                    bolinha(categoria.icone, categoria.cor, 44),
                    ft.Column(
                        [
                            ft.Text(categoria.nome, font_family=FONTE_BOLD, size=15, no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS),
                            ft.Text(f"{qtd} lançamento{'s' if qtd != 1 else ''}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    ft.PopupMenuButton(items=acoes, icon=ft.Icons.MORE_VERT_ROUNDED),
                ],
                spacing=10,
            ),
            ft.Text(formatar(total), size=22, font_family=FONTE_BLACK, color=None if total else ft.Colors.ON_SURFACE_VARIANT),
        ]
        if despesa and categoria.limite:
            parte = total / categoria.limite
            passou = total > categoria.limite
            linhas += [
                ft.ProgressBar(
                    value=min(parte, 1),
                    color=COR_DESPESA if passou else categoria.cor,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    bar_height=8,
                    border_radius=6,
                ),
                ft.Text(
                    f"Passou {formatar(total - categoria.limite)} do limite de {formatar(categoria.limite)}"
                    if passou
                    else f"Restam {formatar(categoria.limite - total)} de {formatar(categoria.limite)}",
                    size=12,
                    color=COR_DESPESA if passou else ft.Colors.ON_SURFACE_VARIANT,
                ),
            ]
        else:
            linhas.append(
                ft.Text(
                    f"Média dos 3 meses anteriores: {formatar(media)}" if media else "Sem histórico nos meses anteriores",
                    size=12,
                    color=ft.Colors.ON_SURFACE_VARIANT,
                )
            )
        return realce(ft.Container(
            ft.Column(linhas, spacing=8),
            padding=16,
            border_radius=RAIO,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            on_click=lambda _: self.abrir_detalhe(categoria),
            height=170,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            col={"xs": 12, "sm": 6, "lg": 4, "xl": 3},
        ))

    def abrir_detalhe(self, categoria: Categoria) -> None:
        self.detalhe = categoria
        self.atualizar()

    def fechar_detalhe(self, _=None) -> None:
        self.detalhe = None
        self.atualizar()

    def visao_detalhe(self, categoria: Categoria) -> list[ft.Control]:
        filhas = [c for c in self.repo.listar() if c.pai_id == categoria.id]
        ano, mes = self.seletor.ano, self.seletor.mes
        total, qtd = self.soma(self.totais(ano, mes), categoria, filhas)
        pontos = self.historico(categoria, filhas, 6)
        anteriores = [v for _, _, v in pontos[-4:-1]]
        media = sum(anteriores) // len(anteriores) if anteriores else 0
        maior = max((v for _, _, v in pontos), default=0) or 1
        grafico = fc.BarChart(
            groups=[
                fc.BarChartGroup(
                    x=i,
                    rods=[
                        fc.BarChartRod(
                            from_y=0,
                            to_y=round(v / 100, 2),
                            width=26,
                            color=categoria.cor if i == len(pontos) - 1 else ft.Colors.with_opacity(0.45, categoria.cor),
                            border_radius=8,
                            tooltip=fc.BarChartRodTooltip(text=f"{MESES[m - 1]}\n{formatar(v)}", text_style=estilo_tooltip()),
                        )
                    ],
                )
                for i, (_, m, v) in enumerate(pontos)
            ],
            max_y=round(maior / 100 * 1.15, 2),
            left_axis=fc.ChartAxis(show_labels=False, label_size=0),
            bottom_axis=fc.ChartAxis(
                labels=[
                    fc.ChartAxisLabel(value=i, label=ft.Text(MESES[m - 1][:3], size=13, color=ft.Colors.ON_SURFACE_VARIANT))
                    for i, (_, m, _) in enumerate(pontos)
                ],
                label_size=30,
            ),
            horizontal_grid_lines=None,
            vertical_grid_lines=None,
            tooltip=tooltip_barras(),
            interactive=True,
            expand=True,
        )
        cor_valor = COR_RECEITA if categoria.tipo == "receita" else COR_DESPESA
        movs = RepositorioMovimentacoes(self.con).listar_categoria(categoria.id, ano, mes)

        def numero(rotulo, valor, cor=None):
            return cartao(
                ft.Column(
                    [ft.Text(rotulo, size=12, color=ft.Colors.ON_SURFACE_VARIANT), ft.Text(valor, size=18, font_family=FONTE_BLACK, color=cor)],
                    spacing=2,
                ),
                height=86,
                col={"xs": 6, "md": 3},
            )

        numeros = [
            numero(f"Em {MESES[mes - 1].lower()}", formatar(total)),
            numero("Lançamentos", str(qtd)),
            numero("Média 3 meses", formatar(media)),
        ]
        if categoria.limite:
            numeros.append(
                numero(
                    "Limite do mês",
                    formatar(categoria.limite),
                    COR_DESPESA if total > categoria.limite else None,
                )
            )
        else:
            numeros.append(
                cartao(
                    ft.TextButton("Definir limite", icon=ft.Icons.FLAG_ROUNDED, on_click=lambda _: self.abrir_formulario(categoria)),
                    height=86,
                    col={"xs": 6, "md": 3},
                )
            )

        def adicionar(_):
            contas = RepositorioContas(self.con).listar()
            hoje = date.today()
            data = hoje.isoformat() if (ano, mes) == (hoje.year, hoje.month) else f"{ano:04d}-{mes:02d}-01"
            if not contas:
                avisar(self._page, "Cadastre uma conta primeiro", erro=True)
                return
            FormularioMovimentacao(
                self._page,
                self.con,
                self.atualizar,
                inicial=Movimentacao(categoria.tipo, 0, data, contas[0].id, categoria_id=categoria.id),
            ).abrir()

        def linha(m):
            sinal = 1 if m["tipo"] == "receita" else -1
            nome_cat = m["categoria_nome"] if m["categoria_id"] != categoria.id else ""
            return ft.Container(
                ft.Row(
                    [
                        bolinha(m["categoria_icone"], m["categoria_cor"], 34),
                        ft.Column(
                            [
                                ft.Text(m["descricao"] or m["categoria_nome"], font_family=FONTE_SEMI),
                                ft.Text(
                                    ", ".join(x for x in [data_amigavel(m["data"]), nome_cat, m["conta_nome"]] if x),
                                    size=12,
                                    color=ft.Colors.ON_SURFACE_VARIANT,
                                ),
                            ],
                            spacing=0,
                            expand=True,
                        ),
                        ft.Text(formatar(sinal * m["valor"], sinal=True), font_family=FONTE_BOLD, color=cor_valor),
                    ],
                    spacing=12,
                ),
                padding=ft.Padding.symmetric(vertical=6),
                on_click=lambda _: FormularioMovimentacao(self._page, self.con, self.atualizar, mov_de(m)).abrir(),
            )

        nome = ft.Row(
            [
                ft.IconButton(ft.Icons.ARROW_BACK_ROUNDED, tooltip="Voltar", on_click=self.fechar_detalhe),
                bolinha(categoria.icone, categoria.cor, 46),
                ft.Text(categoria.nome, size=24, font_family=FONTE_BLACK, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True),
            ],
            spacing=10,
            expand=not compacto(),
        )
        botoes = ft.Row(
            [
                ft.OutlinedButton("Editar", icon=ft.Icons.EDIT_ROUNDED, on_click=lambda _: self.abrir_formulario(categoria)),
                ft.FilledButton("Adicionar aqui", icon=ft.Icons.ADD, on_click=adicionar),
            ],
            spacing=8,
            wrap=True,
            run_spacing=8,
        )
        return [
            ft.Column([nome, botoes], spacing=10) if compacto() else ft.Row([nome, botoes], spacing=10),
            self.seletor,
            ft.ResponsiveRow(numeros, spacing=12, run_spacing=12),
            cartao(ft.Column([ft.Text("Últimos 6 meses", font_family=FONTE_BOLD, size=16), ft.Container(grafico, height=170)], spacing=8)),
            cartao(
                ft.Column(
                    [ft.Text(f"Lançamentos de {MESES[mes - 1].lower()}", font_family=FONTE_BOLD, size=16)]
                    + ([linha(m) for m in movs] or [vazio("Nada nesta categoria neste mês")]),
                    spacing=2,
                )
            ),
        ]

    def recarregar(self) -> None:
        self.menu_tipo.items = [
            ft.PopupMenuItem(content=nome, checked=self.tipo_atual() == chave, on_click=lambda _, chave=chave: self.escolher_tipo(chave))
            for chave, nome in (("despesa", "Gastos"), ("receita", "Entradas"))
        ]
        if self.detalhe:
            atual = self.repo.obter(self.detalhe.id)
            if atual:
                self.detalhe = atual
                self.controls = self.visao_detalhe(atual)
                return
            self.detalhe = None
        self.controls = self.visao_lista
        totais = self.totais(self.seletor.ano, self.seletor.mes)
        arvore = self.repo.em_arvore(self.tipo_atual())
        somas = [(pai, filhas, self.soma(totais, pai, filhas)[0]) for pai, filhas in arvore]
        somas.sort(key=lambda x: (-x[2], x[0].nome))
        geral = sum(v for _, _, v in somas)
        acima = [p.nome for p, f, v in somas if p.limite and v > p.limite]
        texto = f"{'Gasto' if self.tipo_atual() == 'despesa' else 'Recebido'} em {MESES[self.seletor.mes - 1].lower()}: {formatar(geral)}"
        if acima:
            texto += f".  Acima do limite: {', '.join(acima)}"
        self.resumo.value = texto
        self.grade.controls = [self.cartao_categoria(p, f, totais) for p, f, _ in somas] or [
            vazio("Nenhuma categoria")
        ]
