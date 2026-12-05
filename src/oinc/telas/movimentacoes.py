import sqlite3
from datetime import date

import flet as ft

from oinc.erros import ErroValidacao
from oinc.modelos import METODOS, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.rapido import interpretar
from oinc.telas.componentes import (
    COR_DESPESA,
    COR_RECEITA,
    CampoData,
    SeletorMes,
    avisar,
    bolinha,
    confirmar,
    data_amigavel,
    titulo,
    vazio,
)
from oinc.telas.tema import FONTE_SEMI, RAIO
from oinc.util import formatar, para_centavos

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
                ft.Segment("despesa", label=ft.Text("Despesa")),
                ft.Segment("receita", label=ft.Text("Receita")),
                ft.Segment("transferencia", label=ft.Text("Transferência")),
            ],
            selected=[tipo],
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
            value=str(parcelas),
            keyboard_type=ft.KeyboardType.NUMBER,
            input_filter=ft.NumbersOnlyInputFilter(),
            width=110,
        )
        self.categoria = ft.Dropdown(label="Categoria", expand=True, enable_filter=True, editable=True)
        self.linha_destino = ft.Row([self.destino])
        self.linha_categoria = ft.Row([self.categoria])
        self.linha_metodo = ft.Row([self.metodo, self.parcelas])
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

        self.dialogo = ft.AlertDialog(
            modal=True,
            title=ft.Text("Editar lançamento" if mov else "Novo lançamento"),
            content=ft.Container(
                ft.Column(
                    [
                        self.tipo,
                        ft.Row([self.valor, self.data]),
                        ft.Row([self.descricao]),
                        self.linha_categoria,
                        ft.Row([self.conta]),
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
        self.linha_categoria.visible = tipo != "transferencia"
        self.linha_metodo.visible = tipo != "transferencia"
        self.conta.label = "Da conta" if tipo == "transferencia" else "Conta"
        self.parcelas.visible = tipo == "despesa" and self.mov is None and self.metodo.value == "credito"

    def mudar_tipo(self, _):
        tipo = self.tipo_atual()
        self.preencher_categorias(tipo)
        self.ajustar_campos(tipo)
        self.dialogo.update()

    def mudar_metodo(self, _):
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


class BarraRapida(ft.Container):
    def __init__(self, page: ft.Page, con: sqlite3.Connection, ao_salvar):
        self._page = page
        self.con = con
        self.ao_salvar = ao_salvar
        self.repo = RepositorioMovimentacoes(con)
        self.dica = ft.Text(
            "Escreva o valor e o que foi. Ex.: 4 vendinha, 25 uber pix, 600 notebook 6x, +1500 salário",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )
        self.campo = ft.TextField(
            hint_text="Gastei quanto? Ex.: 4 vendinha",
            prefix_icon=ft.Icons.BOLT_ROUNDED,
            border_radius=RAIO,
            filled=True,
            fill_color=ft.Colors.SURFACE_CONTAINER_LOW,
            border_color=ft.Colors.OUTLINE_VARIANT,
            focused_border_color=ft.Colors.PRIMARY,
            on_change=self.prever,
            on_submit=self.enviar,
            suffix=ft.IconButton(ft.Icons.SEND_ROUNDED, tooltip="Salvar", on_click=self.enviar),
            expand=True,
        )
        super().__init__(ft.Column([ft.Row([self.campo]), self.dica], spacing=4))

    def _montar(self):
        rascunho = interpretar(self.campo.value or "")
        sugestao = self.repo.sugestao(rascunho.descricao) if rascunho.descricao else None
        tipo = rascunho.tipo or (sugestao["tipo"] if sugestao else "despesa")
        contas = RepositorioContas(self.con).listar()
        mov = Movimentacao(
            tipo=tipo,
            valor=rascunho.valor,
            data=date.today().isoformat(),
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
            self.dica.value = (
                "Escreva o valor e o que foi. Ex.: 4 vendinha, 25 uber pix, 600 notebook 6x, +1500 salário"
            )
            self.dica.color = ft.Colors.ON_SURFACE_VARIANT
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
        final = "Enter para salvar" if mov.categoria_id else "Enter para escolher a categoria"
        self.dica.value = ", ".join(p for p in partes if p) + f".  {final}"
        self.dica.color = ft.Colors.PRIMARY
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
        self.dica.value = "Escreva o valor e o que foi. Ex.: 4 vendinha, 25 uber pix, 600 notebook 6x, +1500 salário"
        self.dica.color = ft.Colors.ON_SURFACE_VARIANT
        self.ao_salvar()


class TelaMovimentacoes(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, spacing=14)
        self._page = page
        self.con = con
        self.repo = RepositorioMovimentacoes(con)
        self.seletor = SeletorMes(lambda *_: self.atualizar())
        self.filtro_conta = ft.Dropdown(
            label="Conta",
            width=200,
            value=TODAS,
            on_select=lambda _: self.atualizar(),
        )
        self.busca = ft.TextField(
            hint_text="Buscar em todos os meses (ex.: vendinha)",
            prefix_icon=ft.Icons.SEARCH_ROUNDED,
            border_radius=RAIO,
            dense=True,
            on_change=lambda _: self.atualizar(),
            width=320,
        )
        self.lista = ft.ListView(expand=True, spacing=2)
        self.totais = ft.Text(color=ft.Colors.ON_SURFACE_VARIANT)
        self.controls = [
            ft.Row(
                [
                    titulo("Lançamentos"),
                    ft.FilledButton("Novo", icon=ft.Icons.ADD, on_click=lambda _: self.abrir_formulario()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            BarraRapida(page, con, self.atualizar),
            ft.Row([self.seletor, self.filtro_conta, self.busca], wrap=True, spacing=16),
            self.totais,
            self.lista,
        ]

    def atualizar(self, *_):
        self.recarregar()
        self._page.update()

    def abrir_formulario(self, mov: Movimentacao | None = None) -> None:
        if not RepositorioContas(self.con).listar():
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        FormularioMovimentacao(self._page, self.con, self.atualizar, mov).abrir()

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
            ft.AlertDialog(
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

    def item(self, m: dict, mostrar_ano: bool = False) -> ft.ListTile:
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
        detalhes = [data_amigavel(m["data"]) if not mostrar_ano else m["data"][8:10] + "/" + m["data"][5:7] + "/" + m["data"][:4], categoria, contas]
        if m.get("metodo"):
            detalhes.append(METODOS.get(m["metodo"], ""))
        selos = []
        if m.get("parcela_total"):
            selos.append(f"{m['parcela_numero']}/{m['parcela_total']}")
        if m.get("fixa_id"):
            selos.append("Fixa")
        titulo_item = ft.Row(
            [ft.Text(m["descricao"] or categoria, font_family=FONTE_SEMI)]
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
        return ft.ListTile(
            leading=bolinha(nome_icone, cor),
            title=titulo_item,
            subtitle=ft.Text(", ".join(d for d in detalhes if d)),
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
            ),
            on_click=lambda _: self.abrir_formulario(mov),
        )

    def recarregar(self) -> None:
        contas = RepositorioContas(self.con).listar()
        self.filtro_conta.options = [ft.DropdownOption(key=TODAS, text="Todas")] + [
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
        else:
            movs = self.repo.listar_mes(self.seletor.ano, self.seletor.mes, conta_id)
        receitas = sum(m["valor"] for m in movs if m["tipo"] == "receita")
        despesas = sum(m["valor"] for m in movs if m["tipo"] == "despesa")
        prefixo = f'Busca por "{termo}" em todos os meses: ' if termo else ""
        self.totais.value = (
            f"{prefixo}{len(movs)} lançamentos   Entrou {formatar(receitas)}   Saiu {formatar(despesas)}"
        )
        self.seletor.disabled = bool(termo)
        self.lista.controls = [self.item(m, mostrar_ano=bool(termo)) for m in movs] or [
            vazio(
                "Nada encontrado" if termo else "Nenhum lançamento neste mês",
                "" if termo else "Use a barra acima para registrar rapidinho.",
            )
        ]
