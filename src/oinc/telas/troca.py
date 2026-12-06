import sqlite3
from datetime import date, timedelta
from pathlib import Path

import flet as ft

from oinc.servicos import troca
from oinc.telas.componentes import CampoData, avisar, informar
from oinc.telas.tema import FONTE_BOLD
from oinc.util import formatar_data, para_data, somar_meses


def seletor_arquivos(page: ft.Page) -> ft.FilePicker:
    seletor = next((s for s in page.services if isinstance(s, ft.FilePicker)), None)
    if seletor is None:
        seletor = ft.FilePicker()
        page.services.append(seletor)
        page.update()
    return seletor


def periodo_rapido(nome: str, hoje: date | None = None) -> tuple[date | None, date | None]:
    hoje = hoje or date.today()
    inicio_mes = hoje.replace(day=1)
    if nome == "mes":
        return inicio_mes, hoje
    if nome == "anterior":
        ano, mes = somar_meses(hoje.year, hoje.month, -1)
        return date(ano, mes, 1), inicio_mes - timedelta(days=1)
    if nome == "30":
        return hoje - timedelta(days=29), hoje
    if nome == "ano":
        return date(hoje.year, 1, 1), hoje
    return None, None


ATALHOS = [("mes", "Este mês"), ("anterior", "Mês passado"), ("30", "Últimos 30 dias"), ("ano", "Este ano"), ("tudo", "Tudo")]


def abrir_troca(page: ft.Page, con: sqlite3.Connection, ao_importar) -> None:
    inicio_padrao, fim_padrao = periodo_rapido("mes")
    de = CampoData(page, inicio_padrao, col={"xs": 12, "sm": 6})
    ate = CampoData(page, fim_padrao, col={"xs": 12, "sm": 6})
    de.label, ate.label = "De", "Até"
    escolha = {"atual": "mes"}
    chips = {
        chave: ft.Chip(
            ft.Text(texto),
            selected=chave == "mes",
            show_checkmark=False,
            selected_color=ft.Colors.PRIMARY_CONTAINER,
            on_select=lambda _, chave=chave: mudar_atalho(chave),
        )
        for chave, texto in ATALHOS
    }
    datas = ft.ResponsiveRow([de, ate], spacing=12, run_spacing=12)

    def mudar_atalho(chave: str):
        escolha["atual"] = chave
        for nome, chip in chips.items():
            chip.selected = nome == chave
        inicio, fim = periodo_rapido(chave)
        datas.visible = chave != "tudo"
        if inicio and fim:
            de.value, ate.value = formatar_data(inicio), formatar_data(fim)
            de.error = ate.error = None
        page.update()

    def periodo() -> tuple[date | None, date | None] | None:
        if escolha["atual"] == "tudo":
            return None, None
        try:
            inicio, fim = para_data(de.value), para_data(ate.value)
        except ValueError:
            avisar(page, "Confira as datas. Use o formato dd/mm/aaaa.", erro=True)
            return None
        if inicio > fim:
            avisar(page, "A data inicial precisa ser antes da final.", erro=True)
            return None
        return inicio, fim

    async def exportar(_):
        escolhido = periodo()
        if escolhido is None:
            return
        inicio, fim = escolhido
        dados = troca.exportar(con, inicio, fim)
        conteudo = troca.para_bytes(dados)
        nome = troca.nome_arquivo(inicio, fim)
        try:
            caminho = await seletor_arquivos(page).save_file(
                dialog_title="Salvar dados do Oinc",
                file_name=nome,
                allowed_extensions=["json"],
                file_type=ft.FilePickerFileType.CUSTOM,
                src_bytes=conteudo,
            )
        except Exception:
            avisar(page, "Não consegui salvar o arquivo.", erro=True)
            return
        if not caminho and not page.web:
            return
        if caminho and not page.web:
            arquivo = Path(caminho)
            if not arquivo.exists() or arquivo.stat().st_size == 0:
                arquivo.write_bytes(conteudo)
        total = len(dados["tabelas"]["movimentacao"])
        avisar(page, f"Exportei {total} {'lançamento' if total == 1 else 'lançamentos'} para {Path(caminho).name if caminho else nome}")

    async def importar(_):
        arquivos = await seletor_arquivos(page).pick_files(
            dialog_title="Escolha o arquivo exportado pelo Oinc",
            allowed_extensions=["json"],
            file_type=ft.FilePickerFileType.CUSTOM,
            with_data=True,
        )
        if not arquivos:
            return
        arquivo = arquivos[0]
        try:
            conteudo = arquivo.bytes or (Path(arquivo.path).read_bytes() if arquivo.path else b"")
            resultado = troca.importar(con, troca.ler(conteudo))
        except troca.ErroTroca as erro:
            avisar(page, str(erro), erro=True)
            return
        except Exception:
            avisar(page, "Não consegui importar esse arquivo.", erro=True)
            return
        page.pop_dialog()
        ao_importar()
        informar(page, "Dados importados", troca.resumo(resultado), ft.Icons.TASK_ALT_ROUNDED)

    def secao(icone, titulo_secao, texto, *controles):
        return ft.Container(
            ft.Column(
                [
                    ft.Row([ft.Icon(icone, color=ft.Colors.PRIMARY), ft.Text(titulo_secao, size=16, font_family=FONTE_BOLD)], spacing=8),
                    ft.Text(texto, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                    *controles,
                ],
                spacing=10,
            ),
            padding=16,
            border_radius=16,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        )

    conteudo = ft.Column(
        [
            secao(
                ft.Icons.UPLOAD_ROUNDED,
                "Exportar",
                "Gera um arquivo com os lançamentos do período, junto com suas contas, categorias, cofrinhos e contas fixas.",
                ft.Row(list(chips.values()), wrap=True, spacing=8, run_spacing=8),
                datas,
                ft.Row([ft.FilledButton("Exportar arquivo", icon=ft.Icons.SAVE_ALT_ROUNDED, on_click=exportar)], alignment=ft.MainAxisAlignment.END),
            ),
            secao(
                ft.Icons.DOWNLOAD_ROUNDED,
                "Importar",
                "Junta um arquivo exportado no celular ou no computador com o que já está aqui. "
                "O que for novo entra, o que foi editado ou excluído do outro lado muda aqui também, e o que já existe não se repete.",
                ft.Row([ft.OutlinedButton("Escolher arquivo", icon=ft.Icons.FOLDER_OPEN_ROUNDED, on_click=importar)], alignment=ft.MainAxisAlignment.END),
            ),
        ],
        spacing=12,
        tight=True,
        scroll=ft.ScrollMode.AUTO,
        width=560,
    )
    page.show_dialog(
        ft.AlertDialog(
            inset_padding=ft.Padding.symmetric(horizontal=12, vertical=24),
            title=ft.Text("Exportar e importar dados"),
            content=conteudo,
            actions=[ft.TextButton("Fechar", on_click=lambda _: page.pop_dialog())],
        )
    )
