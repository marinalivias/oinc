import sqlite3
from pathlib import Path

import flet as ft

from oinc.importacao.importador import Importador
from oinc.importacao.leitores import info_fatura, ler_arquivo, texto_pdf
from oinc.modelos import Conta
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.telas.componentes import compacto, janela_dialogo, COR_DESPESA, COR_RECEITA, avisar, informar, seletor_arquivos
from oinc.telas.tema import FONTE_BOLD, FONTE_SEMI
from oinc.util import formatar, formatar_data

NOMES_BANCO = {"nubank": "Nubank", "mercadopago": "Mercado Pago", "nubank_cartao": "Cartão Nubank"}


def sugerir_conta(con: sqlite3.Connection, banco: str) -> str | None:
    repo = RepositorioContas(con)
    if banco == "nubank_cartao":
        return next((c.id for c in repo.cartoes() if "nubank" in c.nome.lower()), None)
    chave = NOMES_BANCO[banco].lower().replace(" ", "")
    return next((c.id for c in repo.listar() if c.tipo != "cartao" and chave in c.nome.lower().replace(" ", "")), None)


def criar_conta(con: sqlite3.Connection, banco: str, nome: str, info=None) -> str:
    if banco == "nubank_cartao":
        return RepositorioContas(con).salvar(
            Conta(
                nome=nome,
                tipo="cartao",
                dia_fechamento=info.dia_fechamento if info else 1,
                dia_vencimento=info.dia_vencimento if info else 10,
                limite=info.limite if info else None,
            )
        ).id
    return RepositorioContas(con).salvar(Conta(nome=nome, tipo="corrente")).id


def atualizar_limite(con: sqlite3.Connection, conta_id: str, info) -> None:
    repo = RepositorioContas(con)
    conta = repo.obter(conta_id)
    if conta and conta.tipo == "cartao" and info and info.limite and conta.limite != info.limite:
        conta.limite = info.limite
        repo.salvar(conta)


def conta_do_banco(con: sqlite3.Connection, banco: str, info=None) -> str:
    conta_id = sugerir_conta(con, banco) or criar_conta(con, banco, NOMES_BANCO[banco], info)
    atualizar_limite(con, conta_id, info)
    return conta_id


NOVA = "__nova__"


def escolher_contas(page: ft.Page, con: sqlite3.Connection, lidos: dict, continuar) -> None:
    repo = RepositorioContas(con)
    campos = {}
    linhas = []
    for banco, (quantas, info, nomes) in lidos.items():
        cartao = banco == "nubank_cartao"
        contas = repo.cartoes() if cartao else [c for c in repo.listar() if c.tipo != "cartao"]
        escolha = ft.Dropdown(
            label="Escolha a conta",
            options=[ft.DropdownOption(key=c.id, text=c.nome) for c in contas] + [ft.DropdownOption(key=NOVA, text="Criar conta nova")],
            value=None if contas else NOVA,
            dense=True,
            expand=True,
        )
        nome = ft.TextField(label="Nome da conta nova", hint_text="Cartão de crédito" if cartao else "Conta corrente", dense=True, visible=escolha.value == NOVA)

        def mudar(_, escolha=escolha, nome=nome):
            nome.visible = escolha.value == NOVA
            escolha.error = None
            escolha.update()
            nome.update()

        escolha.on_select = mudar
        campos[banco] = (escolha, nome, info)
        tipo = "Fatura de cartão" if cartao else "Extrato de conta"
        linhas.append(
            ft.Column(
                [
                    ft.Text(f"{tipo}: {quantas} lançamentos", font_family=FONTE_SEMI),
                    ft.Text(", ".join(nomes), size=12, color=ft.Colors.ON_SURFACE_VARIANT, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Row([escolha]),
                    nome,
                ],
                spacing=8,
            )
        )

    def confirmar(_):
        contas = {}
        for escolha, nome, _info in campos.values():
            if not escolha.value:
                escolha.error = "Escolha uma conta ou crie uma nova"
                escolha.update()
                return
            if escolha.value == NOVA and not (nome.value or "").strip():
                nome.error = "Dê um nome para a conta"
                nome.update()
                return
        for banco, (escolha, nome, info) in campos.items():
            if escolha.value == NOVA:
                texto = (nome.value or "").strip()
                if not texto:
                    nome.error = "Dê um nome para a conta"
                    nome.update()
                    return
                contas[banco] = criar_conta(con, banco, texto, info)
            else:
                contas[banco] = escolha.value
                atualizar_limite(con, escolha.value, info)
        page.pop_dialog()
        continuar(contas)

    page.show_dialog(
        janela_dialogo(
            modal=True,
            title=ft.Text("De qual conta é?"),
            content=ft.Container(ft.Column(linhas, spacing=18, tight=True, scroll=None if compacto() else ft.ScrollMode.AUTO), width=440),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Continuar", on_click=confirmar),
            ],
        )
    )


async def importar_extratos(page: ft.Page, con: sqlite3.Connection, ao_terminar) -> None:
    arquivos = await seletor_arquivos(page).pick_files(
        dialog_title="Escolha extratos e faturas em PDF ou CSV",
        allowed_extensions=["pdf", "csv"],
        allow_multiple=True,
    )
    if not arquivos:
        return
    transacoes = []
    lidos: dict[str, tuple[int, object, list[str]]] = {}
    nao_lidos = []
    for arquivo in arquivos:
        if not arquivo.path:
            continue
        try:
            banco, lidas = ler_arquivo(Path(arquivo.path))
            info = info_fatura(texto_pdf(Path(arquivo.path))) if banco == "nubank_cartao" else None
        except Exception:
            banco, lidas, info = None, [], None
        if not banco:
            nao_lidos.append(arquivo.name)
            continue
        quantas, info_antiga, nomes = lidos.get(banco, (0, None, []))
        lidos[banco] = (quantas + len(lidas), info or info_antiga, nomes + [arquivo.name])
        transacoes += lidas
    if not transacoes:
        avisar(page, "Não reconheci esses arquivos. Use o PDF ou CSV do extrato da conta ou da fatura do cartão.", erro=True)
        return

    def continuar(contas: dict[str, str]) -> None:
        if "nubank" in contas and "nubank_cartao" not in contas:
            cartao = sugerir_conta(con, "nubank_cartao")
            if cartao:
                contas["nubank_cartao"] = cartao
        importador = Importador(con, contas)
        itens = importador.preparar(transacoes)
        if all(i.acao in ("duplicado", "par", "registrado") for i in itens):
            registrados = sum(i.acao == "registrado" for i in itens)
            if registrados:
                importador.aplicar(itens)
            informar(page, "Nada novo", "Tudo o que está nesses arquivos já estava no app.")
            ao_terminar()
            return
        revisar_dialogo(page, con, importador, itens, nao_lidos, ao_terminar)

    escolher_contas(page, con, lidos, continuar)


def revisar_dialogo(page, con, importador, itens, nao_lidos, ao_terminar) -> None:
    categorias = RepositorioCategorias(con)
    opcoes = {}
    for tipo in ("despesa", "receita"):
        lista = []
        for pai, filhas in categorias.em_arvore(tipo):
            lista.append(ft.DropdownOption(key=pai.id, text=pai.nome))
            lista += [ft.DropdownOption(key=f.id, text=f"{pai.nome} / {f.nome}") for f in filhas]
        opcoes[tipo] = lista

    novos = [i for i in itens if i.acao in ("despesa", "receita")]
    transferencias = [i for i in itens if i.acao in ("transferencia", "converter")]
    caixinhas = [i for i in itens if i.acao == "cofrinho"]
    duplicados = [i for i in itens if i.acao == "duplicado"]
    registrados = [i for i in itens if i.acao == "registrado"]
    para_revisar = [i for i in novos if i.revisar]

    def linha(item):
        escolha = ft.Dropdown(
            options=opcoes[item.acao],
            value=item.categoria_id,
            dense=True,
            enable_filter=True,
            editable=True,
            width=260,
        )

        def mudar(_):
            item.categoria_id = escolha.value

        escolha.on_select = mudar
        nome = ft.Column(
            [
                ft.Text(item.descricao, font_family=FONTE_SEMI, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Text(formatar_data(item.transacao.data), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            spacing=0,
            expand=True,
        )
        valor = ft.Text(
            formatar(item.valor if item.acao == "receita" else -item.valor, sinal=True),
            color=COR_RECEITA if item.acao == "receita" else COR_DESPESA,
            font_family=FONTE_BOLD,
        )
        if compacto():
            escolha.width = None
            escolha.expand = True
            return ft.Column([ft.Row([nome, valor], spacing=10), ft.Row([escolha])], spacing=6)
        valor.width, valor.text_align = 110, ft.TextAlign.RIGHT
        return ft.Row([nome, valor, escolha], spacing=10)

    resumo = [
        f"{len(novos)} lançamentos novos",
        f"{len(transferencias)} transferências entre as suas contas",
        f"{len(caixinhas)} movimentos de caixinhas (viram cofrinhos)",
    ]
    if duplicados:
        resumo.append(f"{len(duplicados)} já tinham sido importados e serão ignorados")
    if registrados:
        resumo.append(f"{len(registrados)} você já tinha lançado e não vão entrar de novo")
    if nao_lidos:
        resumo.append(f"Não li: {', '.join(nao_lidos)}")
    conteudo = [ft.Text(texto) for texto in resumo]
    if para_revisar:
        conteudo += [
            ft.Divider(),
            ft.Text(
                f"Confira a categoria destes {len(para_revisar)}. Depois o app lembra sozinho:",
                font_family=FONTE_BOLD,
            ),
        ] + [linha(i) for i in para_revisar]

    if registrados:

        def ja_lancado(item):
            def trocar(e):
                item.acao = item.acao_original if e.control.value else "registrado"

            nome = ft.Column(
                [
                    ft.Text(item.descricao, font_family=FONTE_SEMI, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    ft.Text(formatar_data(item.transacao.data), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                spacing=0,
                expand=True,
            )
            valor = ft.Text(formatar(item.valor), font_family=FONTE_BOLD)
            marcar = ft.Checkbox(label="Importar mesmo assim", value=False, on_change=trocar)
            if compacto():
                return ft.Column([ft.Row([nome, valor], spacing=10), marcar], spacing=2)
            return ft.Row([nome, valor, marcar], spacing=10)

        conteudo += [
            ft.Divider(),
            ft.Text("Já lançados por você (ficam de fora):", font_family=FONTE_BOLD),
        ] + [ja_lancado(i) for i in registrados]

    def confirmar(_):
        contagem = importador.aplicar(itens)
        page.pop_dialog()
        informar(
            page,
            "Extratos importados",
            f"{contagem['lancamentos']} lançamentos, {contagem['transferencias']} transferências e "
            f"{contagem['cofrinhos']} movimentos de caixinhas entraram no app.",
            ft.Icons.TASK_ALT_ROUNDED,
        )
        ao_terminar()

    page.show_dialog(
        janela_dialogo(
            modal=True,
            title=ft.Text("Importar extratos"),
            content=ft.Container(ft.Column(conteudo, spacing=12 if compacto() else 8, scroll=None if compacto() else ft.ScrollMode.AUTO), width=720, height=None if compacto() else 480),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Importar", icon=ft.Icons.DOWNLOAD_DONE_ROUNDED, on_click=confirmar, disabled=not (novos or transferencias or caixinhas)),
            ],
        )
    )
