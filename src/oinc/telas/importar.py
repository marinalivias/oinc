import sqlite3
from pathlib import Path

import flet as ft

from oinc.importacao.importador import Importador
from oinc.importacao.leitores import info_fatura, ler_arquivo, texto_pdf
from oinc.modelos import Conta
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.contas import RepositorioContas
from oinc.telas.componentes import COR_DESPESA, COR_RECEITA, avisar, informar
from oinc.telas.tema import FONTE_BOLD, FONTE_SEMI
from oinc.util import formatar, formatar_data

NOMES_BANCO = {"nubank": "Nubank", "mercadopago": "Mercado Pago", "nubank_cartao": "Cartão Nubank"}


def conta_do_banco(con: sqlite3.Connection, banco: str, info=None) -> str:
    repo = RepositorioContas(con)
    nome = NOMES_BANCO[banco]
    if banco == "nubank_cartao":
        for conta in repo.cartoes():
            if "nubank" in conta.nome.lower():
                if info and info.limite and conta.limite != info.limite:
                    conta.limite = info.limite
                    repo.salvar(conta)
                return conta.id
        return repo.salvar(
            Conta(
                nome=nome,
                tipo="cartao",
                dia_fechamento=info.dia_fechamento if info else 1,
                dia_vencimento=info.dia_vencimento if info else 10,
                limite=info.limite if info else None,
            )
        ).id
    chave = nome.lower().replace(" ", "")
    for conta in repo.listar():
        if conta.tipo != "cartao" and chave in conta.nome.lower().replace(" ", ""):
            return conta.id
    return repo.salvar(Conta(nome=nome, tipo="corrente")).id


async def importar_extratos(page: ft.Page, con: sqlite3.Connection, ao_terminar) -> None:
    seletor = next((s for s in page.services if isinstance(s, ft.FilePicker)), None)
    if seletor is None:
        seletor = ft.FilePicker()
        page.services.append(seletor)
        page.update()
    arquivos = await seletor.pick_files(
        dialog_title="Escolha extratos e faturas (PDF ou CSV do Nubank, PDF do Mercado Pago)",
        allowed_extensions=["pdf", "csv"],
        allow_multiple=True,
    )
    if not arquivos:
        return
    transacoes = []
    contas: dict[str, str] = {}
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
        contas.setdefault(banco, conta_do_banco(con, banco, info))
        transacoes += lidas
    if not transacoes:
        avisar(page, "Não consegui ler esses arquivos. Use o PDF do extrato do Nubank ou do Mercado Pago.", erro=True)
        return
    if "nubank" in contas and "nubank_cartao" not in contas:
        cartao = next((c for c in RepositorioContas(con).cartoes() if "nubank" in c.nome.lower()), None)
        if cartao:
            contas["nubank_cartao"] = cartao.id
    importador = Importador(con, contas)
    itens = importador.preparar(transacoes)
    if all(i.acao in ("duplicado", "par") for i in itens):
        informar(page, "Nada novo", "Tudo o que está nesses arquivos já foi importado antes.")
        return
    revisar_dialogo(page, con, importador, itens, nao_lidos, ao_terminar)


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
    transferencias = [i for i in itens if i.acao == "transferencia"]
    caixinhas = [i for i in itens if i.acao == "cofrinho"]
    duplicados = [i for i in itens if i.acao == "duplicado"]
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
        return ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(item.descricao, font_family=FONTE_SEMI, no_wrap=True, overflow=ft.TextOverflow.ELLIPSIS),
                        ft.Text(formatar_data(item.transacao.data), size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=0,
                    expand=True,
                ),
                ft.Text(
                    formatar(item.valor if item.acao == "receita" else -item.valor, sinal=True),
                    color=COR_RECEITA if item.acao == "receita" else COR_DESPESA,
                    font_family=FONTE_BOLD,
                    width=110,
                    text_align=ft.TextAlign.RIGHT,
                ),
                escolha,
            ],
            spacing=10,
        )

    resumo = [
        f"{len(novos)} lançamentos novos",
        f"{len(transferencias)} transferências entre as suas contas",
        f"{len(caixinhas)} movimentos de caixinhas (viram cofrinhos)",
    ]
    if duplicados:
        resumo.append(f"{len(duplicados)} já estavam no app e serão ignorados")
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
        ft.AlertDialog(
            modal=True,
            title=ft.Text("Importar extratos"),
            content=ft.Container(ft.Column(conteudo, spacing=8, scroll=ft.ScrollMode.AUTO), width=720, height=480),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Importar", icon=ft.Icons.DOWNLOAD_DONE_ROUNDED, on_click=confirmar, disabled=not (novos or transferencias or caixinhas)),
            ],
        )
    )
