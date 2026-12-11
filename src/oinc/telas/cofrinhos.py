import sqlite3
from datetime import date

import flet as ft

from oinc.erros import ErroValidacao
from oinc.modelos import Cofrinho
from oinc.repositorios.cofrinhos import RepositorioCofrinhos
from oinc.repositorios.contas import RepositorioContas
from oinc.telas.componentes import janela_dialogo, par, compacto, CORES, ICONES, CampoData, avisar, informar, realce, bolinha, confirmar, icone, titulo, vazio, ComoFunciona
from oinc.telas.tema import FONTE_BLACK, FONTE_BOLD, FONTE_SEMI, RAIO
from oinc.util import MESES, formatar, para_centavos, para_data

CORES_COFRINHO = {"#F2C14E": "Moeda", **CORES}


class TelaCofrinhos(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection):
        super().__init__(expand=True, spacing=14, scroll=ft.ScrollMode.AUTO)
        self._page = page
        self.con = con
        self.repo = RepositorioCofrinhos(con)
        self.resumo = ft.Row(spacing=16, vertical_alignment=ft.CrossAxisAlignment.CENTER)
        self.grade = ft.ResponsiveRow(spacing=12, run_spacing=12)
        self.controls = [
            ft.Row(
                [
                    titulo("Cofrinhos"),
                    ft.FilledButton("Novo cofrinho", icon=ft.Icons.ADD, on_click=lambda _: self.formulario()),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                wrap=compacto(),
                run_spacing=10,
            ),
            ft.Container(
                self.resumo,
                bgcolor=ft.Colors.TERTIARY_CONTAINER,
                border_radius=RAIO + 4,
                padding=18,
            ),
            self.grade,
        ]

    def atualizar(self, *_):
        self.recarregar()
        self._page.update()

    def recarregar(self) -> None:
        cofrinhos = self.repo.listar()
        total = self.repo.total_guardado()
        por_mes = sum(self.repo.por_mes(c) or 0 for c in cofrinhos)
        self.resumo.controls = [
            ft.Image(src="mascote_feliz.svg" if total else "mascote.svg", width=72, height=72),
            ft.Column(
                [
                    ft.Text("Guardado nos cofrinhos", color=ft.Colors.ON_TERTIARY_CONTAINER, font_family=FONTE_SEMI),
                    ft.Text(formatar(total), size=28, font_family=FONTE_BLACK),
                    ft.Text(
                        f"Para cumprir os prazos, guarde {formatar(por_mes)} por mês" if por_mes else "Crie metas para viagens, reserva, presentes...",
                        size=12,
                        color=ft.Colors.ON_TERTIARY_CONTAINER,
                    ),
                ],
                spacing=2,
                expand=True,
            ),
        ]
        self.grade.controls = [self.cartao(c) for c in cofrinhos] or [
            vazio("Nenhum cofrinho ainda", "Crie uma meta e vá guardando aos pouquinhos.")
        ]

    def cartao(self, c: Cofrinho) -> ft.Container:
        guardado = self.repo.guardado(c.id)
        parte = guardado / c.meta
        mensal = self.repo.por_mes(c)
        if guardado >= c.meta:
            rodape = "Meta batida!"
        elif c.prazo:
            prazo = date.fromisoformat(c.prazo)
            rodape = f"Até {MESES[prazo.month - 1].lower()} de {prazo.year}: guarde {formatar(mensal or 0)} por mês"
        else:
            rodape = f"Faltam {formatar(c.meta - guardado)}"
        if c.rendimento and guardado > 0:
            rodape += f". Rende cerca de {formatar(round(guardado * c.rendimento / 100))} por mês"
        return realce(ft.Container(
            ft.Column(
                [
                    ft.Row(
                        [
                            bolinha(c.icone, c.cor, 46),
                            ft.Column(
                                [
                                    ft.Text(c.nome, size=16, font_family=FONTE_BOLD),
                                    ft.Text("Conta no saldo atual", size=11, color=ft.Colors.PRIMARY, visible=bool(c.contar_no_saldo)),
                                ],
                                spacing=0,
                                expand=True,
                            ),
                            ft.PopupMenuButton(
                                items=[
                                    ft.PopupMenuItem(content="Editar", icon=ft.Icons.EDIT, on_click=lambda _: self.formulario(c)),
                                    ft.PopupMenuItem(content="Zerar", icon=ft.Icons.RESTART_ALT_ROUNDED, on_click=lambda _: self.zerar(c)),
                                    ft.PopupMenuItem(content="Excluir", icon=ft.Icons.DELETE, on_click=lambda _: self.excluir(c)),
                                ]
                            ),
                        ],
                        spacing=10,
                    ),
                    ft.Row(
                        [
                            ft.Text(formatar(guardado), size=24, font_family=FONTE_BLACK),
                            ft.Text(f"de {formatar(c.meta)}", color=ft.Colors.ON_SURFACE_VARIANT),
                        ],
                        spacing=6,
                        vertical_alignment=ft.CrossAxisAlignment.END,
                    ),
                    ft.ProgressBar(value=min(parte, 1), color=c.cor, bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST, bar_height=12, border_radius=8),
                    ft.Text(f"{min(parte, 1) * 100:.0f}%   {rodape}", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.Row(
                        [
                            ft.FilledButton("Guardar", icon=ft.Icons.ADD_ROUNDED, on_click=lambda _: self.movimentar(c, 1)),
                            ft.OutlinedButton("Tirar", icon=ft.Icons.REMOVE_ROUNDED, on_click=lambda _: self.movimentar(c, -1), disabled=guardado <= 0),
                            ft.TextButton("Atualizar saldo", icon=ft.Icons.TRENDING_UP_ROUNDED, on_click=lambda _: self.atualizar_saldo(c)),
                        ],
                        spacing=8,
                        wrap=True,
                    ),
                ],
                spacing=10,
            ),
            padding=18,
            border_radius=RAIO,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
            height=236,
            col={"xs": 12, "md": 6, "xl": 4},
        ))

    def movimentar(self, c: Cofrinho, sinal: int) -> None:
        contas = RepositorioContas(self.con).listar()
        if not contas:
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        valor = ft.TextField(label="Valor", prefix=ft.Text("R$ "), autofocus=True, expand=True)
        data = CampoData(self._page, expand=True)
        conta = ft.Dropdown(
            label="Sai da conta" if sinal > 0 else "Volta para a conta",
            options=[ft.DropdownOption(key=x.id, text=x.nome) for x in contas],
            value=self.repo.conta_usual(c.id) or contas[0].id,
            expand=True,
        )
        mexer = ft.Switch(
            label="Tirar da conta" if sinal > 0 else "Devolver para a conta",
            value=True,
        )
        explicacao = ft.Text(
            "Desligue para só registrar o valor no cofrinho, sem mudar o saldo das contas "
            "(por exemplo, dinheiro que já estava guardado em outro lugar ou que você gastou direto da caixinha).",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )
        linha_conta = ft.Row([conta])

        def mudar(_):
            linha_conta.visible = bool(mexer.value)
            dialogo.update()

        mexer.on_change = mudar

        def salvar(_):
            try:
                centavos = para_centavos(valor.value)
                dia = data.data_iso()
            except ValueError:
                valor.error = "Valor inválido"
                dialogo.update()
                return
            try:
                self.repo.movimentar(c.id, conta.value, sinal * centavos, dia, afeta_conta=bool(mexer.value))
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self._page.pop_dialog()
            if sinal > 0 and self.repo.guardado(c.id) >= c.meta:
                informar(self._page, "Meta batida!", f"Você completou o cofrinho {c.nome}. O porquinho está orgulhoso.", ft.Icons.CELEBRATION_ROUNDED)
            else:
                avisar(self._page, f"{formatar(centavos)} {'guardado em' if sinal > 0 else 'tirado de'} {c.nome}")
            self.atualizar()

        dialogo = janela_dialogo(
            modal=True,
            title=ft.Text(f"Guardar em {c.nome}" if sinal > 0 else f"Tirar de {c.nome}"),
            content=ft.Container(ft.Column([par(valor, data), mexer, linha_conta, explicacao], tight=True, spacing=14), width=460),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                ft.FilledButton("Confirmar", on_click=salvar),
            ],
        )
        self._page.show_dialog(dialogo)

    def atualizar_saldo(self, c: Cofrinho) -> None:
        contas = RepositorioContas(self.con).listar()
        if not contas:
            avisar(self._page, "Cadastre uma conta primeiro", erro=True)
            return
        guardado = self.repo.guardado(c.id)
        valor = ft.TextField(
            label="Quanto tem na caixinha agora?",
            prefix=ft.Text("R$ "),
            value=formatar(guardado).removeprefix("R$ "),
            autofocus=True,
            expand=True,
        )
        data = CampoData(self._page, expand=True)
        conta = ft.Dropdown(
            label="Caixinha de qual conta",
            options=[ft.DropdownOption(key=x.id, text=x.nome) for x in contas],
            value=self.repo.conta_usual(c.id) or contas[0].id,
            expand=True,
            visible=len(contas) > 1,
        )
        rendeu = ft.Checkbox(label="A diferença é rendimento", value=True)
        explicacao = ft.Text(
            f"Hoje o app conta {formatar(guardado)} aqui. Se a caixinha rendeu, informe o saldo que aparece no banco: "
            "a diferença vira uma entrada de rendimento. Desmarque se for só um acerto de um valor que já existia antes de usar o app.",
            size=12,
            color=ft.Colors.ON_SURFACE_VARIANT,
        )

        def salvar(_):
            try:
                centavos = para_centavos(valor.value)
                dia = data.data_iso()
            except ValueError:
                valor.error = "Valor inválido"
                dialogo.update()
                return
            diferenca = self.repo.atualizar_saldo(c.id, centavos, conta.value, dia, bool(rendeu.value))
            self._page.pop_dialog()
            if diferenca:
                avisar(self._page, f"{c.nome}: {formatar(diferenca, sinal=True)}" + (" de rendimento" if rendeu.value and diferenca > 0 else ""))
            self.atualizar()

        dialogo = janela_dialogo(
            modal=True,
            title=ft.Text(f"Atualizar {c.nome}"),
            content=ft.Container(ft.Column([explicacao, par(valor, data), ft.Row([conta]), rendeu], tight=True, spacing=14), width=480),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                ft.FilledButton("Salvar", on_click=salvar),
            ],
        )
        self._page.show_dialog(dialogo)

    def zerar(self, c: Cofrinho) -> None:
        guardado = self.repo.guardado(c.id)
        if guardado <= 0:
            avisar(self._page, f"O cofrinho {c.nome} já está zerado.", erro=True, titulo_aviso="Nada para zerar")
            return
        contas = [x for x in RepositorioContas(self.con).listar() if x.tipo != "cartao"]
        escolha = ft.RadioGroup(
            value="devolver",
            content=ft.Column(
                [
                    ft.Radio(value="devolver", label="Devolver o dinheiro para a conta"),
                    ft.Radio(value="acerto", label="Só zerar (o dinheiro já não está mais lá)"),
                ],
                spacing=4,
            ),
        )
        conta = ft.Dropdown(
            label="Conta",
            options=[ft.DropdownOption(key=x.id, text=x.nome) for x in contas],
            value=self.repo.conta_usual(c.id) or (contas[0].id if contas else None),
            expand=True,
            visible=len(contas) > 1,
        )

        def confirmar(_):
            valor = self.repo.zerar(c.id, conta.value, date.today().isoformat(), escolha.value == "devolver")
            self._page.pop_dialog()
            avisar(self._page, f"{c.nome} zerado: {formatar(valor)}")
            self.atualizar()

        self._page.show_dialog(
            janela_dialogo(
                modal=True,
                icon=ft.Icon(ft.Icons.RESTART_ALT_ROUNDED, color=ft.Colors.PRIMARY, size=36),
                title=ft.Text(f"Zerar {c.nome}?"),
                content=ft.Container(
                    ft.Column(
                        [
                            ft.Text(f"Hoje tem {formatar(guardado)} aqui. O cofrinho continua existindo, só o saldo volta a zero."),
                            escolha,
                            ft.Row([conta]),
                        ],
                        tight=True,
                        spacing=12,
                    ),
                    width=440,
                ),
                actions=[ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()), ft.FilledButton("Zerar", on_click=confirmar)],
            )
        )

    def excluir(self, c: Cofrinho) -> None:
        def executar():
            try:
                self.repo.excluir(c.id)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self.atualizar()
            avisar(self._page, f"Cofrinho {c.nome} excluído")

        confirmar(self._page, "Excluir cofrinho", f"Deseja excluir o cofrinho {c.nome}?", executar)

    def formulario(self, c: Cofrinho | None = None) -> None:
        nome = ft.TextField(label="Nome", value=c.nome if c else "", hint_text="Viagem, reserva, presente...", autofocus=True, expand=True)
        meta = ft.TextField(label="Meta", prefix=ft.Text("R$ "), value=formatar(c.meta).removeprefix("R$ ") if c else "", expand=True)
        prazo = ft.TextField(
            label="Prazo (opcional)",
            hint_text="mm/aaaa",
            value=f"{c.prazo[5:7]}/{c.prazo[:4]}" if c and c.prazo else "",
            expand=True,
        )
        simbolo = ft.Dropdown(
            label="Ícone",
            options=[ft.DropdownOption(key=k, text=v, leading_icon=ft.Icon(icone(k))) for k, v in ICONES.items()],
            value=c.icone if c and c.icone in ICONES else "savings_rounded",
            menu_height=320,
            expand=True,
        )
        cor = ft.Dropdown(
            label="Cor",
            options=[ft.DropdownOption(key=k, text=v, leading_icon=ft.Icon(ft.Icons.CIRCLE, color=k)) for k, v in CORES_COFRINHO.items()],
            value=c.cor if c and c.cor in CORES_COFRINHO else "#F2C14E",
            expand=True,
        )

        no_saldo = ft.Switch(label="Contar no saldo atual", value=bool(c.contar_no_saldo) if c else False)
        rende = ft.TextField(
            label="Rende por mês (%)",
            value=f"{c.rendimento:.2f}".replace(".", ",") if c and c.rendimento else "",
            hint_text="Ex.: 0,85",
            helper="Vazio se não rende. 100% do CDI dá uns 0,85",
            suffix=ft.Text("%"),
            expand=True,
        )
        explicacao_saldo = ComoFunciona(
            "Ligado: o que está aqui soma no Saldo atual do Início, como dinheiro disponível (bom para caixinhas que você usa no dia a dia). "
            "Desligado: fica separado, como dinheiro guardado.",
            "O que é isso?",
        )

        def salvar(_):
            try:
                centavos = para_centavos(meta.value)
            except ValueError:
                meta.error = "Valor inválido"
                dialogo.update()
                return
            data_prazo = None
            if (prazo.value or "").strip():
                try:
                    mes, ano = prazo.value.strip().split("/")
                    fim = para_data(f"28/{int(mes):02d}/{ano}")
                    data_prazo = fim.replace(day=1).isoformat()
                except ValueError:
                    prazo.error = "Use mm/aaaa"
                    dialogo.update()
                    return
            try:
                taxa = float(rende.value.replace("%", "").replace(",", ".").strip()) if (rende.value or "").strip() else None
            except ValueError:
                rende.error = "Use um número, como 0,85"
                dialogo.update()
                return
            novo = Cofrinho(
                nome=nome.value,
                meta=centavos,
                prazo=data_prazo,
                cor=cor.value,
                icone=simbolo.value,
                contar_no_saldo=1 if no_saldo.value else 0,
                rendimento=taxa,
            )
            if c:
                novo.id = c.id
            try:
                self.repo.salvar(novo)
            except ErroValidacao as erro:
                avisar(self._page, str(erro), erro=True)
                return
            self._page.pop_dialog()
            self.atualizar()
            avisar(self._page, f"Cofrinho {novo.nome} {'atualizado' if c else 'criado'}")

        dialogo = janela_dialogo(
            modal=True,
            title=ft.Text("Editar cofrinho" if c else "Novo cofrinho"),
            content=ft.Container(
                ft.Column([ft.Row([nome]), par(meta, prazo), par(simbolo, cor), ft.Row([rende]), no_saldo, explicacao_saldo], tight=True, spacing=14),
                width=460,
            ),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: self._page.pop_dialog()),
                ft.FilledButton("Salvar", on_click=salvar),
            ],
        )
        self._page.show_dialog(dialogo)
