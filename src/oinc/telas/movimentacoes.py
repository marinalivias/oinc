import sqlite3
from datetime import date

import flet as ft

from oinc import preferencias

from oinc.erros import ErroValidacao
from oinc.modelos import METODOS, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.rapido import interpretar
from oinc.telas.componentes import (
    janela_dialogo,
    par,
    compacto,
    caixa_viva,
    ComoFunciona,
    COR_DESPESA,
    COR_RECEITA,
    CampoData,
    SeletorPeriodo,
    estilo_filtro,
    linha_clicavel,
    linha_filtros,
    pilula,
    avisar,
    bolinha,
    cartao,
    confirmar,
    data_amigavel,
    titulo,
    vazio,
)
from oinc.telas.importar import importar_extratos
from oinc.telas.tema import FONTE_BLACK, FONTE_BOLD, FONTE_SEMI, RAIO
from oinc.util import MESES, formatar, formatar_data, para_centavos

DIAS_SEMANA = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]

TODAS = "todas"
SEM_METODO = "nenhum"


def mov_de(m: dict) -> Movimentacao:
    return Movimentacao(
        tipo=m["tipo"],
        valor=m["valor"],
        data=m["data"],
        conta_id=m["conta_id"],
        descricao=m["descricao"],
        categoria_id=m["categoria_id"],
        conta_destino_id=m["conta_destino_id"],
        metodo=m.get("metodo"),
        grupo_id=m.get("grupo_id"),
        parcela_numero=m.get("parcela_numero"),
        parcela_total=m.get("parcela_total"),
        fixa_id=m.get("fixa_id"),
        id=m["id"],
    )


class FormularioMovimentacao:
    def __init__(
        self,
        page: ft.Page,
        con: sqlite3.Connection,
        ao_salvar,
        mov: Movimentacao | None = None,
        inicial: Movimentacao | None = None,
        parcelas: int = 1,
    ):
        self.page = page
        self.con = con
        self.ao_salvar = ao_salvar
        self.mov = mov
        self.contas = RepositorioContas(con).listar()
        self.categorias = RepositorioCategorias(con)
        base = mov or inicial

        tipo = base.tipo if base else "despesa"
        self.tipo = ft.SegmentedButton(
            segments=[
                ft.Segment("despesa", label=ft.Text("Gasto", no_wrap=True)),
                ft.Segment("receita", label=ft.Text("Entrada", no_wrap=True)),
                ft.Segment("transferencia", label=ft.Text("Transf." if compacto() else "Transferência", no_wrap=True), visible=len(self.contas) > 1),
            ],
            selected=[tipo],
            show_selected_icon=not compacto(),
            style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=8)) if compacto() else None,
            on_change=self.mudar_tipo,
        )
        self.valor = ft.TextField(
            label="Valor",
            prefix=ft.Text("R$ "),
            keyboard_type=ft.KeyboardType.NUMBER,
            value=formatar(base.valor).removeprefix("R$ ") if base and base.valor else "",
            autofocus=True,
            expand=True,
        )
        self.data = CampoData(page, date.fromisoformat(base.data) if base else None, expand=True)
        self.descricao = ft.TextField(label="Descrição", value=base.descricao if base else "", expand=True)
        self.conta = ft.Dropdown(
            label="Conta",
            options=[ft.DropdownOption(key=c.id, text=c.nome) for c in self.contas],
            value=base.conta_id if base and base.conta_id else (self.contas[0].id if self.contas else None),
            expand=True,
        )
        self.destino = ft.Dropdown(
            label="Para a conta",
            options=[ft.DropdownOption(key=c.id, text=c.nome) for c in self.contas],
            value=base.conta_destino_id if base else None,
            expand=True,
        )
        self.metodo = ft.Dropdown(
            label="Pagamento",
            options=[ft.DropdownOption(key=SEM_METODO, text="Não informar")]
            + [ft.DropdownOption(key=k, text=v) for k, v in METODOS.items()],
            value=(base.metodo if base and base.metodo else SEM_METODO),
            on_select=self.mudar_metodo,
            expand=True,
        )
        self.parcelas = ft.TextField(
            label="Parcelas",
            tooltip="Compra parcelada no cartão, carnê, boleto ou combinada no Pix: cria uma parcela por mês",
            value=str(parcelas),
            keyboard_type=ft.KeyboardType.NUMBER,
            input_filter=ft.NumbersOnlyInputFilter(),
            width=110,
        )
        self.categoria = ft.Dropdown(label="Categoria", expand=True, enable_filter=True, editable=True)
        self.linha_conta = ft.Row([self.conta], visible=len(self.contas) > 1)
        self.linha_destino = ft.Row([self.destino])
        self.linha_categoria = ft.Row([self.categoria])
        self.linha_metodo = par(self.metodo, self.parcelas)
        self.aviso_parcela = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        if mov and mov.parcela_total:
            self.aviso_parcela.value = (
                f"Parcela {mov.parcela_numero} de {mov.parcela_total}. A edição muda só esta parcela."
            )
        if mov and mov.fixa_id:
            self.aviso_parcela.value = "Lançamento de uma conta fixa."
        self.aviso_parcela.visible = bool(self.aviso_parcela.value)
        self.preencher_categorias(tipo, base.categoria_id if base else None)
        self.ajustar_campos(tipo)

        self.dialogo = janela_dialogo(
            modal=True,
            title=ft.Text("Editar lançamento" if mov else "Novo lançamento"),
            content=ft.Container(
                ft.Column(
                    [
                        self.tipo,
                        par(self.valor, self.data),
                        ft.Row([self.descricao]),
                        self.linha_categoria,
                        self.linha_conta,
                        self.linha_destino,
                        self.linha_metodo,
                        self.aviso_parcela,
                    ],
                    tight=True,
                    spacing=14,
                ),
                width=500,
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Salvar", on_click=self.salvar),
            ],
        )

    def abrir(self) -> None:
        self.page.show_dialog(self.dialogo)

    def tipo_atual(self) -> str:
        return self.tipo.selected[0]

    def preencher_categorias(self, tipo: str, selecionada: str | None = None) -> None:
        if tipo == "transferencia":
            self.categoria.options = []
            self.categoria.value = None
            return
        opcoes = []
        for pai, filhas in self.categorias.em_arvore(tipo):
            opcoes.append(ft.DropdownOption(key=pai.id, text=pai.nome))
            opcoes += [ft.DropdownOption(key=f.id, text=f"{pai.nome} / {f.nome}") for f in filhas]
        self.categoria.options = opcoes
        chaves = {o.key for o in opcoes}
        self.categoria.value = selecionada if selecionada in chaves else None

    def ajustar_campos(self, tipo: str) -> None:
        self.linha_destino.visible = tipo == "transferencia"
        self.linha_conta.visible = len(self.contas) > 1
        self.linha_categoria.visible = tipo != "transferencia"
        self.linha_metodo.visible = tipo != "transferencia"
        self.conta.label = "Da conta" if tipo == "transferencia" else "Conta"
        self.parcelas.visible = tipo == "despesa" and self.mov is None

    def mudar_tipo(self, _):
        tipo = self.tipo_atual()
        self.preencher_categorias(tipo)
        self.ajustar_campos(tipo)
        self.dialogo.update()

    def mudar_metodo(self, _):
        cartoes = [c for c in self.contas if c.tipo == "cartao"]
        if self.metodo.value == "credito" and cartoes and self.conta.value not in {c.id for c in cartoes}:
            self.conta.value = cartoes[0].id
        self.ajustar_campos(self.tipo_atual())
        self.dialogo.update()

    def salvar(self, _):
        self.valor.error = None
        self.data.error = None
        try:
            valor = para_centavos(self.valor.value)
        except ValueError:
            self.valor.error = "Valor inválido"
            self.dialogo.update()
            return
        try:
            data = self.data.data_iso()
        except ValueError:
            self.data.error = "Data inválida"
            self.dialogo.update()
            return
        tipo = self.tipo_atual()
        mov = Movimentacao(
            tipo=tipo,
            valor=valor,
            data=data,
            conta_id=self.conta.value,
            descricao=self.descricao.value,
            categoria_id=self.categoria.value,
            conta_destino_id=self.destino.value,
            metodo=None if tipo == "transferencia" or self.metodo.value == SEM_METODO else self.metodo.value,
        )
        if self.mov:
            mov.id = self.mov.id
            mov.grupo_id = self.mov.grupo_id
            mov.parcela_numero = self.mov.parcela_numero
            mov.parcela_total = self.mov.parcela_total
            mov.fixa_id = self.mov.fixa_id
        repo = RepositorioMovimentacoes(self.con)
        try:
            if self.parcelas.visible and int(self.parcelas.value or 1) > 1:
                repo.salvar_parcelado(mov, int(self.parcelas.value))
            else:
                repo.salvar(mov)
        except ErroValidacao as erro:
            avisar(self.page, str(erro), erro=True)
            return
        self.page.pop_dialog()
        self.ao_salvar()
        if self.mov:
            avisar(self.page, "Lançamento atualizado")
        else:
            nomes = {"despesa": "Gasto", "receita": "Entrada", "transferencia": "Transferência"}
            avisar(self.page, f"{nomes.get(mov.tipo, 'Lançamento')} de {formatar(mov.valor)} salvo")


class BarraRapida(ft.Container):
    def __init__(self, page: ft.Page, con: sqlite3.Connection, ao_salvar):
        self._page = page
        self.con = con
        self.ao_salvar = ao_salvar
        self.repo = RepositorioMovimentacoes(con)
        self.dica = ft.Text(size=12, color=ft.Colors.ON_SURFACE_VARIANT, visible=False)
        self.ajuda = ComoFunciona(
            "Escreva o valor e o que foi, em qualquer ordem: 4 vendinha, 25 uber pix ontem, 80 mercado 12/11, "
            "600 notebook 6x, +1500 salário. Pix, débito, crédito e dinheiro viram a forma de pagamento; "
            "ontem, dia 3 ou 12/11 viram a data; 6x vira parcelas; + ou recebi vira entrada. "
            "Se a descrição já apareceu antes, o app usa a mesma categoria e conta.",
            "Como escrever?",
        )
        self.campo = ft.TextField(
            hint_text="Gastei quanto? Ex.: 4 vendinha",
            prefix_icon=ft.Icons.BOLT_ROUNDED,
            content_padding=ft.Padding.symmetric(horizontal=14, vertical=20),
            border_radius=RAIO,
            filled=True,
            fill_color=ft.Colors.SURFACE_CONTAINER_LOW,
            border_color=ft.Colors.OUTLINE_VARIANT,
            focused_border_color=ft.Colors.PRIMARY,
            on_change=self.prever,
            on_submit=self.enviar,
            suffix_icon=ft.IconButton(ft.Icons.SEND_ROUNDED, tooltip="Salvar", on_click=self.enviar),
            expand=True,
        )
        super().__init__(ft.Column([ft.Row([self.campo]), self.dica, self.ajuda], spacing=2))

    def _montar(self):
        rascunho = interpretar(self.campo.value or "")
        sugestao = self.repo.sugestao(rascunho.descricao) if rascunho.descricao else None
        tipo = rascunho.tipo or (sugestao["tipo"] if sugestao else "despesa")
        contas = RepositorioContas(self.con).listar()
        mov = Movimentacao(
            tipo=tipo,
            valor=rascunho.valor,
            data=(rascunho.data or date.today()).isoformat(),
            conta_id=(sugestao or {}).get("conta_id") or (contas[0].id if contas else None),
            descricao=rascunho.descricao,
            categoria_id=(sugestao or {}).get("categoria_id") if sugestao and sugestao["tipo"] == tipo else None,
            metodo=rascunho.metodo or (sugestao or {}).get("metodo"),
        )
        return rascunho, mov

    def prever(self, _):
        try:
            rascunho, mov = self._montar()
        except ValueError:
            self.dica.visible = False
            self.dica.update()
            return
        partes = [("Entrada de " if mov.tipo == "receita" else "") + formatar(rascunho.valor)]
        if rascunho.descricao:
            partes.append(rascunho.descricao)
        if mov.categoria_id:
            categoria = RepositorioCategorias(self.con).obter(mov.categoria_id)
            partes.append(f"em {categoria.nome}" if categoria else "")
        if mov.metodo:
            partes.append(METODOS[mov.metodo])
        if rascunho.parcelas > 1:
            partes.append(f"em {rascunho.parcelas}x")
        if rascunho.data:
            partes.append(f"em {formatar_data(rascunho.data)}")
        final = "Enter para salvar" if mov.categoria_id else "Enter para escolher a categoria"
        self.dica.value = ", ".join(p for p in partes if p) + f".  {final}"
        self.dica.color = ft.Colors.PRIMARY
        self.dica.visible = True
        self.dica.update()

    def enviar(self, _):
        try:
            rascunho, mov = self._montar()
        except ValueError as erro:
            avisar(self._page, str(erro), erro=True)
            return
        if not mov.conta_id:
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        if not mov.categoria_id:
            FormularioMovimentacao(
                self._page, self.con, self.depois, inicial=mov, parcelas=rascunho.parcelas
            ).abrir()
            return
        try:
            criadas = self.repo.salvar_parcelado(mov, rascunho.parcelas)
        except ErroValidacao as erro:
            avisar(self._page, str(erro), erro=True)
            return
        categoria = RepositorioCategorias(self.con).obter(mov.categoria_id)

        def desfazer(_):
            for c in criadas:
                self.repo.excluir(c.id)
            self.ao_salvar()

        self._page.show_dialog(
            ft.SnackBar(
                ft.Text(f"Salvo: {mov.descricao or categoria.nome}, {formatar(mov.valor)} em {categoria.nome}"),
                action="Desfazer",
                on_action=desfazer,
                duration=5000,
            )
        )
        self.depois()

    def depois(self):
        self.campo.value = ""
        self.dica.visible = False
        self.ao_salvar()


class TelaMovimentacoes(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, spacing=14, scroll=ft.ScrollMode.AUTO)
        self._page = page
        self.con = con
        self.repo = RepositorioMovimentacoes(con)
        self.varias_contas = False
        self.seletor = SeletorPeriodo(lambda *_: self.atualizar())
        self.filtro_conta = ft.Dropdown(
            leading_icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
            width=230,
            dense=True,
            content_padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            **estilo_filtro(),
            value=preferencias.ler().get("lanc_conta") or TODAS,
            on_select=self.mudar_conta,
        )
        self.busca = ft.TextField(
            hint_text="Buscar em todos os meses (ex.: vendinha)",
            prefix_icon=ft.Icons.SEARCH_ROUNDED,
            content_padding=ft.Padding.symmetric(horizontal=12, vertical=12),
            **estilo_filtro(),
            on_change=lambda _: self.atualizar(),
            width=340,
        )
        self.botao_busca = ft.IconButton(ft.Icons.SEARCH_ROUNDED, tooltip="Buscar", on_click=self.alternar_busca)
        self.menu_conta = ft.PopupMenuButton(icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, tooltip="Escolher a conta", visible=False)
        if compacto():
            self.busca.width = None
            self.busca.visible = False
            self.seletor.acoes(self.botao_busca, self.menu_conta)
        self.lista = ft.Column(spacing=12)
        self.painel = ft.Column(spacing=12)
        self.totais = ft.Text(color=ft.Colors.ON_SURFACE_VARIANT)
        self.foco: dict | None = None
        self.rotulo_foco = ft.Text(size=13, font_family=FONTE_SEMI)
        self.chip_foco = pilula(
            ft.Row(
                [
                    ft.Container(ft.Icon(ft.Icons.FILTER_ALT_ROUNDED, size=18, color=ft.Colors.PRIMARY), padding=ft.Padding.only(left=12)),
                    self.rotulo_foco,
                    ft.IconButton(ft.Icons.CLOSE_ROUNDED, icon_size=18, tooltip="Tirar filtro", on_click=lambda _: self.desfocar()),
                ],
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            visible=False,
        )
        self.controls = [
            ft.Row(
                [
                    titulo("Lançamentos"),
                    ft.Row(
                        [
                            ft.IconButton(ft.Icons.UPLOAD_FILE_ROUNDED, tooltip="Importar extrato", on_click=self.importar, style=ft.ButtonStyle(side=ft.BorderSide(1, ft.Colors.OUTLINE_VARIANT))),
                            ft.FilledButton("Novo", icon=ft.Icons.ADD, on_click=lambda _: self.abrir_formulario()),
                        ],
                        spacing=8,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            BarraRapida(page, con, self.atualizar),
            linha_filtros(self.seletor, self.filtro_conta, self.chip_foco, self.busca, self.totais),
            ft.ResponsiveRow(
                [
                    ft.Container(self.lista, col={"lg": 8}),
                    ft.Container(self.painel, col={"lg": 4}),
                ],
                spacing=16,
                run_spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
        ]

    def atualizar(self, *_):
        self.recarregar()
        self._page.update()

    def focar(self, ano: int | None = None, mes: int | None = None, conta_id: str | None = None, tipo: str | None = None, categoria_id: str | None = None, rotulo: str = "") -> None:
        self.busca.value = ""
        if ano and mes:
            self.seletor.definir(ano, mes)
        if conta_id:
            self.filtro_conta.value = conta_id
        self.foco = {"tipo": tipo, "categoria_id": categoria_id, "rotulo": rotulo} if tipo or categoria_id else None

    def filtrar(self, **filtro) -> None:
        self.focar(**filtro)
        self.atualizar()

    def desfocar(self) -> None:
        self.foco = None
        self.atualizar()

    def alternar_busca(self, _=None):
        self.busca.visible = not self.busca.visible
        if not self.busca.visible and self.busca.value:
            self.busca.value = ""
            self.recarregar()
        self._page.update()

    def escolher_conta(self, chave: str) -> None:
        self.filtro_conta.value = chave
        self.mudar_conta(None)

    def mudar_conta(self, _):
        preferencias.salvar("lanc_conta", None if self.filtro_conta.value == TODAS else self.filtro_conta.value)
        self.atualizar()

    def abrir_formulario(self, mov: Movimentacao | None = None) -> None:
        if not RepositorioContas(self.con).listar():
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        FormularioMovimentacao(self._page, self.con, self.atualizar, mov).abrir()

    async def importar(self, _):
        await importar_extratos(self._page, self.con, self.atualizar)

    def excluir(self, m: dict) -> None:
        def so_esta():
            self.repo.excluir(m["id"])
            self.atualizar()
            avisar(self._page, "Lançamento excluído")

        if not m.get("grupo_id"):
            confirmar(self._page, "Excluir lançamento", "Deseja excluir esse lançamento?", so_esta)
            return

        def todas(_):
            self._page.pop_dialog()
            self.repo.excluir_grupo(m["grupo_id"])
            self.atualizar()
            avisar(self._page, "Parcelas excluídas")

        def uma(_):
            self._page.pop_dialog()
            so_esta()

        self._page.show_dialog(
            janela_dialogo(
                modal=True,
                title=ft.Text("Excluir parcela"),
                content=ft.Text(f"Essa é a parcela {m['parcela_numero']} de {m['parcela_total']}."),
                actions=[
                    ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                    ft.TextButton("Só esta", on_click=uma),
                    ft.FilledButton("Todas as parcelas", on_click=todas),
                ],
            )
        )

    def item(self, m: dict, mostrar_ano: bool = False, mostrar_data: bool = True) -> ft.ListTile:
        conta_filtrada = self.filtro_conta.value if self.filtro_conta.value != TODAS else None
        if m["tipo"] == "transferencia":
            cor = ft.Colors.OUTLINE
            nome_icone = "swap_horiz_rounded"
            categoria = "Transferência"
            contas = f"{m['conta_nome']} para {m['conta_destino_nome']}"
            entrada = conta_filtrada == m["conta_destino_id"]
            valor = formatar(m["valor"] if entrada else -m["valor"]) if conta_filtrada else formatar(m["valor"])
            cor_valor = None if not conta_filtrada else (COR_RECEITA if entrada else COR_DESPESA)
        else:
            cor = m["categoria_cor"]
            nome_icone = m["categoria_icone"]
            categoria = m["categoria_nome"]
            if m["categoria_pai_nome"]:
                categoria = f"{m['categoria_pai_nome']} / {categoria}"
            contas = m["conta_nome"]
            sinal = 1 if m["tipo"] == "receita" else -1
            valor = formatar(sinal * m["valor"], sinal=True)
            cor_valor = COR_RECEITA if m["tipo"] == "receita" else COR_DESPESA
        quando = formatar_data(m["data"]) if mostrar_ano else data_amigavel(m["data"])
        detalhes = [quando if mostrar_data else "", categoria, contas if self.varias_contas or m["tipo"] == "transferencia" else ""]
        if m.get("metodo"):
            detalhes.append(METODOS.get(m["metodo"], ""))
        selos = []
        if m.get("parcela_total"):
            selos.append(f"{m['parcela_numero']}/{m['parcela_total']}")
        if m.get("fixa_id"):
            selos.append("Fixa")
        if compacto():
            detalhes = [quando if mostrar_data else "", m["categoria_nome"] if m["tipo"] != "transferencia" else contas] + selos
            selos = []
        titulo_item = ft.Row(
            [ft.Text(m["descricao"] or categoria, font_family=FONTE_SEMI, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)]
            + [
                ft.Container(
                    ft.Text(s, size=11, color=ft.Colors.ON_PRIMARY_CONTAINER),
                    bgcolor=ft.Colors.PRIMARY_CONTAINER,
                    border_radius=10,
                    padding=ft.Padding.symmetric(horizontal=7, vertical=1),
                )
                for s in selos
            ],
            spacing=6,
        )
        mov = mov_de(m)
        if compacto():
            titulo_item = titulo_item.controls[0]
        return ft.ListTile(
            leading=bolinha(nome_icone, cor),
            title=titulo_item,
            subtitle=ft.Text(", ".join(d for d in detalhes if d), max_lines=1 if compacto() else None, overflow=ft.TextOverflow.ELLIPSIS, size=12 if compacto() else None),
            trailing=ft.Row(
                [
                    ft.Text(valor, size=15, font_family=FONTE_SEMI, color=cor_valor),
                    ft.PopupMenuButton(
                        items=[
                            ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _: self.abrir_formulario(mov)),
                            ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _: self.excluir(m)),
                        ]
                    ),
                ],
                tight=True,
            ) if not compacto() else ft.Text(valor, size=14, font_family=FONTE_SEMI, color=cor_valor),
            content_padding=ft.Padding.symmetric(horizontal=8) if compacto() else None,
            on_click=lambda _: self.abrir_formulario(mov),
            on_long_press=lambda _: self.excluir(m),
        )

    def grupo_dia(self, dia: str, movs: list[dict]) -> ft.Container:
        saiu = sum(m["valor"] for m in movs if m["tipo"] == "despesa")
        entrou = sum(m["valor"] for m in movs if m["tipo"] == "receita")
        valor_dia = date.fromisoformat(dia)
        nome = data_amigavel(dia)
        if compacto():
            if nome not in ("Hoje", "Ontem"):
                nome = f"{DIAS_SEMANA[valor_dia.weekday()][:3]}, {valor_dia.day} {MESES[valor_dia.month - 1][:3].lower()}"
        elif nome in ("Hoje", "Ontem"):
            nome = f"{nome}, {valor_dia.day} de {MESES[valor_dia.month - 1].lower()}"
        else:
            nome = f"{DIAS_SEMANA[valor_dia.weekday()]}, {valor_dia.day} de {MESES[valor_dia.month - 1].lower()}"
        resumo = []
        if entrou:
            resumo.append(ft.Text(formatar(entrou, sinal=True), size=12, color=COR_RECEITA, font_family=FONTE_SEMI))
        if saiu:
            resumo.append(ft.Text(formatar(-saiu), size=12, color=COR_DESPESA, font_family=FONTE_SEMI))
        return cartao(
            ft.Column(
                [
                    ft.Row(
                        [ft.Text(nome, font_family=FONTE_BOLD, size=14), ft.Row(resumo, spacing=10, tight=True)],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        wrap=True,
                        run_spacing=2,
                    ),
                    ft.Column([self.item(m, mostrar_data=False) for m in movs], spacing=0),
                ],
                spacing=2,
            ),
            padding=ft.Padding.only(left=8, right=8, top=12, bottom=4),
        )

    def bloco(self, titulo_bloco: str, conteudo: list[ft.Control]) -> ft.Container:
        return cartao(ft.Column([ft.Text(titulo_bloco, font_family=FONTE_BOLD, size=15)] + conteudo, spacing=8))

    def montar_painel(self, movs: list[dict], termo: str) -> None:
        receitas = sum(m["valor"] for m in movs if m["tipo"] == "receita")
        gastos = [m for m in movs if m["tipo"] == "despesa"]
        despesas = sum(m["valor"] for m in gastos)

        def numero(rotulo, valor, fundo, cor, ao_clicar=None, dica=None):
            return caixa_viva(
                ft.Column([ft.Text(rotulo, size=12, color=cor, font_family=FONTE_SEMI), ft.Text(valor, size=17, font_family=FONTE_BLACK)], spacing=2),
                bgcolor=fundo,
                border_radius=RAIO,
                padding=12,
                height=74,
                alignment=ft.Alignment.CENTER_LEFT,
                expand=True,
                on_click=(lambda _: ao_clicar()) if ao_clicar and not termo else None,
                tooltip=dica if not termo else None,
            )

        if termo:
            terceiro = numero("Lançamentos", str(len(movs)), ft.Colors.PRIMARY_CONTAINER, ft.Colors.ON_PRIMARY_CONTAINER)
        else:
            terceiro = numero(
                "Sobrou",
                formatar(receitas - despesas, sinal=True),
                ft.Colors.PRIMARY_CONTAINER,
                ft.Colors.ON_PRIMARY_CONTAINER,
                self.desfocar if self.foco else None,
                "Mostrar tudo" if self.foco else None,
            )
        blocos = [
            ft.Row(
                [
                    numero("Entrou", formatar(receitas), ft.Colors.SECONDARY_CONTAINER, ft.Colors.ON_SECONDARY_CONTAINER, lambda: self.filtrar(tipo="receita", rotulo="Só entradas"), "Ver só o que entrou"),
                    numero("Saiu", formatar(despesas), ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER, lambda: self.filtrar(tipo="despesa", rotulo="Só gastos"), "Ver só o que saiu"),
                ],
                spacing=10,
            ),
            ft.Row([terceiro], spacing=10),
        ]
        if gastos:
            if termo:
                meses = {}
                for m in gastos:
                    meses[m["data"][:7]] = meses.get(m["data"][:7], 0) + m["valor"]
                blocos.append(
                    self.bloco(
                        "Por mês",
                        [
                            ft.Row(
                                [ft.Text(f"{MESES[int(k[5:]) - 1]} {k[:4]}", expand=True), ft.Text(formatar(v), font_family=FONTE_SEMI)]
                            )
                            for k, v in sorted(meses.items(), reverse=True)[:8]
                        ]
                        + [
                            ft.Text(
                                f"{len(gastos)} vezes, em média {formatar(despesas // len(gastos))} cada",
                                size=12,
                                color=ft.Colors.ON_SURFACE_VARIANT,
                            )
                        ],
                    )
                )
            categorias = {}
            for m in gastos:
                chave = m["categoria_pai_nome"] or m["categoria_nome"]
                atual_cat = categorias.get(chave, [0, m["categoria_icone"], m["categoria_cor"], m["categoria_pai_id"] or m["categoria_id"]])
                atual_cat[0] += m["valor"]
                categorias[chave] = atual_cat
            topo = max(v[0] for v in categorias.values())
            blocos.append(
                self.bloco(
                    "Por categoria",
                    [
                        self.linha_categoria(nome, valor, icone_, cor, topo, categoria_id, termo)
                        for nome, (valor, icone_, cor, categoria_id) in sorted(categorias.items(), key=lambda x: -x[1][0])[:6]
                    ],
                )
            )
        self.painel.controls = blocos

    def linha_categoria(self, nome, valor, icone_, cor, topo, categoria_id, termo) -> ft.Control:
        linha = ft.Row(
            [
                bolinha(icone_, cor, 28),
                ft.Column(
                    [
                        ft.Row([ft.Text(nome, size=13, expand=True), ft.Text(formatar(valor), size=13, font_family=FONTE_SEMI)]),
                        ft.ProgressBar(value=valor / topo, color=cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, bar_height=5, border_radius=4),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=8,
        )
        if termo or not categoria_id:
            return linha
        return linha_clicavel(linha, lambda: self.filtrar(categoria_id=categoria_id, rotulo=nome), f"Ver só {nome}")

    def recarregar(self) -> None:
        contas = RepositorioContas(self.con).listar()
        self.varias_contas = len(contas) > 1
        self.filtro_conta.visible = self.varias_contas and not compacto()
        self.menu_conta.visible = self.varias_contas and compacto()
        escolhida = self.filtro_conta.value or TODAS
        self.menu_conta.items = [
            ft.PopupMenuItem(content=nome, checked=chave == escolhida, on_click=lambda _, chave=chave: self.escolher_conta(chave))
            for chave, nome in [(TODAS, "Todas as contas")] + [(c.id, c.nome) for c in contas]
        ]
        self.menu_conta.icon = ft.Icons.ACCOUNT_BALANCE_WALLET_ROUNDED if escolhida != TODAS else ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED
        self.menu_conta.icon_color = ft.Colors.PRIMARY if escolhida != TODAS else None
        self.filtro_conta.options = [ft.DropdownOption(key=TODAS, text="Todas as contas")] + [
            ft.DropdownOption(key=c.id, text=c.nome) for c in contas
        ]
        if self.filtro_conta.value not in {o.key for o in self.filtro_conta.options}:
            self.filtro_conta.value = TODAS
        conta_id = None if self.filtro_conta.value == TODAS else self.filtro_conta.value
        termo = (self.busca.value or "").strip()

        if termo:
            movs = self.repo.buscar(termo)
            if conta_id:
                movs = [m for m in movs if conta_id in (m["conta_id"], m["conta_destino_id"])]
        elif self.foco and self.foco["categoria_id"]:
            movs = self.repo.listar_categoria(self.foco["categoria_id"], self.seletor.ano, self.seletor.mes)
            if conta_id:
                movs = [m for m in movs if conta_id in (m["conta_id"], m["conta_destino_id"])]
        else:
            movs = self.repo.listar_mes(self.seletor.ano, self.seletor.mes, conta_id)
        if not termo and self.foco and self.foco["tipo"]:
            movs = [m for m in movs if m["tipo"] == self.foco["tipo"]]
        self.chip_foco.visible = bool(self.foco) and not termo
        self.rotulo_foco.value = self.foco["rotulo"] if self.foco else ""
        prefixo = f'Busca por "{termo}" em todos os meses: ' if termo else ""
        self.totais.value = f"{prefixo}{len(movs)} lançamento{'s' if len(movs) != 1 else ''}"
        self.seletor.disabled = bool(termo)
        if not movs:
            self.lista.controls = [
                cartao(
                    vazio(
                        "Nada encontrado" if termo else "Nenhum lançamento neste mês",
                        "" if termo else "Use a barra acima para registrar rapidinho.",
                    )
                )
            ]
        elif termo:
            self.lista.controls = [cartao(ft.Column([self.item(m, mostrar_ano=True) for m in movs], spacing=0))]
        else:
            dias: dict[str, list[dict]] = {}
            for m in movs:
                dias.setdefault(m["data"], []).append(m)
            self.lista.controls = [self.grupo_dia(dia, itens) for dia, itens in dias.items()]
        self.montar_painel(movs, termo)
