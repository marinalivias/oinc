import sqlite3
import tempfile
from datetime import date, timedelta
from pathlib import Path

import flet as ft

from oinc.db.conexao import caminho_banco
from oinc.importacao.boleto import ler_boleto
from oinc.importacao.leitores import texto_pdf
from oinc.modelos import Movimentacao
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos import troca
from oinc.telas.componentes import CampoData, avisar, cartao, informar, seletor_arquivos, titulo
from oinc.telas.importar import importar_extratos
from oinc.telas.movimentacoes import FormularioMovimentacao
from oinc.telas.tema import FONTE_BOLD
from oinc.util import formatar, formatar_data, para_data, somar_meses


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


def secao(icone, titulo_secao: str, texto: str, *controles, **kwargs) -> ft.Container:
    return cartao(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(
                            ft.Icon(icone, color=ft.Colors.ON_PRIMARY_CONTAINER, size=20),
                            width=38,
                            height=38,
                            border_radius=12,
                            bgcolor=ft.Colors.PRIMARY_CONTAINER,
                            alignment=ft.Alignment.CENTER,
                        ),
                        ft.Text(titulo_secao, size=16, font_family=FONTE_BOLD),
                    ],
                    spacing=10,
                ),
                ft.Text(texto, size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                *controles,
            ],
            spacing=12,
        ),
        **kwargs,
    )


def botao_direita(botao: ft.Control) -> ft.Row:
    return ft.Row([botao], alignment=ft.MainAxisAlignment.END)


async def ler_pdf_escolhido(arquivo) -> str:
    if arquivo.path:
        return texto_pdf(Path(arquivo.path))
    with tempfile.NamedTemporaryFile(suffix=".pdf") as temporario:
        temporario.write(arquivo.bytes or b"")
        temporario.flush()
        return texto_pdf(Path(temporario.name))


class TelaDados(ft.Column):
    def __init__(self, page: ft.Page, con: sqlite3.Connection, ao_mudar):
        super().__init__(expand=True, spacing=14, scroll=ft.ScrollMode.AUTO)
        self._page = page
        self.con = con
        self.ao_mudar = ao_mudar
        inicio, fim = periodo_rapido("mes")
        self.de = CampoData(page, inicio, col={"xs": 12, "sm": 6})
        self.ate = CampoData(page, fim, col={"xs": 12, "sm": 6})
        self.de.label, self.ate.label = "De", "Até"
        self.atalho = "mes"
        self.chips = {
            chave: ft.Chip(
                ft.Text(texto),
                selected=chave == "mes",
                show_checkmark=False,
                selected_color=ft.Colors.PRIMARY_CONTAINER,
                on_select=lambda _, chave=chave: self.mudar_atalho(chave),
            )
            for chave, texto in ATALHOS
        }
        self.datas = ft.ResponsiveRow([self.de, self.ate], spacing=12, run_spacing=12)
        self.numeros = ft.Text(size=13, color=ft.Colors.ON_PRIMARY_CONTAINER)
        aviso = ft.Container(
            ft.Row(
                [
                    ft.Icon(ft.Icons.LOCK_ROUNDED, color=ft.Colors.ON_PRIMARY_CONTAINER, size=30),
                    ft.Column(
                        [
                            ft.Text("Seus dados ficam só neste aparelho", size=16, font_family=FONTE_BOLD, color=ft.Colors.ON_PRIMARY_CONTAINER),
                            ft.Text(
                                "O Oinc não usa internet nem nuvem. Nada sai daqui sozinho: para levar seus dados para outro aparelho, "
                                "exporte um arquivo e importe do outro lado.",
                                size=13,
                                color=ft.Colors.ON_PRIMARY_CONTAINER,
                            ),
                            self.numeros,
                            ft.Text(
                                f"Arquivo dos dados: {caminho_banco()}",
                                size=12,
                                color=ft.Colors.ON_PRIMARY_CONTAINER,
                                selectable=True,
                            ),
                        ],
                        spacing=4,
                        expand=True,
                    ),
                ],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
            padding=18,
            border_radius=18,
            bgcolor=ft.Colors.PRIMARY_CONTAINER,
        )
        self.cartoes = [
                    secao(
                        ft.Icons.UPLOAD_ROUNDED,
                        "Exportar",
                        "Gera um arquivo com os lançamentos do período, junto com suas contas, categorias, cofrinhos e contas fixas.",
                        ft.Row(list(self.chips.values()), wrap=True, spacing=8, run_spacing=8),
                        self.datas,
                        botao_direita(ft.FilledButton("Exportar arquivo", icon=ft.Icons.SAVE_ALT_ROUNDED, on_click=self.exportar)),
                        col={"md": 6},
                    ),
                    secao(
                        ft.Icons.DOWNLOAD_ROUNDED,
                        "Importar arquivo do Oinc",
                        "Junta um arquivo exportado no celular ou no computador com o que já está aqui. "
                        "O que for novo entra, o que foi editado ou excluído do outro lado muda aqui também, e o que já existe não se repete.",
                        botao_direita(ft.OutlinedButton("Escolher arquivo", icon=ft.Icons.FOLDER_OPEN_ROUNDED, on_click=self.importar)),
                        col={"md": 6},
                    ),
                    secao(
                        ft.Icons.RECEIPT_LONG_ROUNDED,
                        "Importar extratos e faturas",
                        "PDF ou CSV do extrato do Nubank, PDF do Mercado Pago e PDF da fatura do cartão Nubank. "
                        "Você revisa tudo antes de salvar, e o que já foi importado não se repete.",
                        botao_direita(ft.OutlinedButton("Escolher extratos", icon=ft.Icons.UPLOAD_FILE_ROUNDED, on_click=self.extratos)),
                        col={"md": 6},
                    ),
                    secao(
                        ft.Icons.QR_CODE_2_ROUNDED,
                        "Importar boleto",
                        "Lê o PDF do boleto, pega o valor, o vencimento e quem cobra, e abre um lançamento já preenchido para você conferir.",
                        botao_direita(ft.OutlinedButton("Escolher boleto", icon=ft.Icons.PICTURE_AS_PDF_ROUNDED, on_click=self.boleto)),
                        col={"md": 6},
                    ),
        ]
        self.controls = [
            titulo("Dados"),
            aviso,
            ft.ResponsiveRow(self.cartoes, spacing=12, run_spacing=12),
        ]

    def recarregar(self) -> None:
        largo = (self._page.width or 0) >= 768
        for indice, cartao_ in enumerate(self.cartoes):
            cartao_.height = (300 if indice < 2 else 180) if largo else None
        def contar(tabela):
            return self.con.execute(f"SELECT COUNT(*) FROM {tabela} WHERE excluido = 0").fetchone()[0]

        movs, contas, cofrinhos = contar("movimentacao"), contar("conta"), contar("cofrinho")
        self.numeros.value = (
            f"{movs} {'lançamento' if movs == 1 else 'lançamentos'}, {contas} {'conta' if contas == 1 else 'contas'} "
            f"e {cofrinhos} {'cofrinho' if cofrinhos == 1 else 'cofrinhos'} guardados aqui."
        )

    def mudar_atalho(self, chave: str) -> None:
        self.atalho = chave
        for nome, chip in self.chips.items():
            chip.selected = nome == chave
        inicio, fim = periodo_rapido(chave)
        self.datas.visible = chave != "tudo"
        if inicio and fim:
            self.de.value, self.ate.value = formatar_data(inicio), formatar_data(fim)
            self.de.error = self.ate.error = None
        self._page.update()

    def periodo(self) -> tuple[date | None, date | None] | None:
        if self.atalho == "tudo":
            return None, None
        try:
            inicio, fim = para_data(self.de.value), para_data(self.ate.value)
        except ValueError:
            avisar(self._page, "Confira as datas. Use o formato dd/mm/aaaa.", erro=True)
            return None
        if inicio > fim:
            avisar(self._page, "A data inicial precisa ser antes da final.", erro=True)
            return None
        return inicio, fim

    def terminou(self) -> None:
        self.recarregar()
        self.ao_mudar()

    async def exportar(self, _):
        escolhido = self.periodo()
        if escolhido is None:
            return
        inicio, fim = escolhido
        dados = troca.exportar(self.con, inicio, fim)
        conteudo = troca.para_bytes(dados)
        nome = troca.nome_arquivo(inicio, fim)
        try:
            caminho = await seletor_arquivos(self._page).save_file(
                dialog_title="Salvar dados do Oinc",
                file_name=nome,
                allowed_extensions=["json"],
                file_type=ft.FilePickerFileType.CUSTOM,
                src_bytes=conteudo,
            )
        except Exception:
            avisar(self._page, "Não consegui salvar o arquivo.", erro=True)
            return
        if not caminho and not self._page.web:
            return
        if caminho and not self._page.web:
            arquivo = Path(caminho)
            if not arquivo.exists() or arquivo.stat().st_size == 0:
                arquivo.write_bytes(conteudo)
        total = len(dados["tabelas"]["movimentacao"])
        avisar(self._page, f"Exportei {total} {'lançamento' if total == 1 else 'lançamentos'} para {Path(caminho).name if caminho else nome}")

    async def importar(self, _):
        arquivos = await seletor_arquivos(self._page).pick_files(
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
            resultado = troca.importar(self.con, troca.ler(conteudo))
        except troca.ErroTroca as erro:
            avisar(self._page, str(erro), erro=True)
            return
        except Exception:
            avisar(self._page, "Não consegui importar esse arquivo.", erro=True)
            return
        self.terminou()
        informar(self._page, "Dados importados", troca.resumo(resultado), ft.Icons.TASK_ALT_ROUNDED)

    async def extratos(self, _):
        await importar_extratos(self._page, self.con, self.terminou)

    async def boleto(self, _):
        contas = [c for c in RepositorioContas(self.con).listar() if c.tipo != "cartao"]
        if not contas:
            avisar(self._page, "Cadastre uma conta primeiro.", erro=True)
            return
        arquivos = await seletor_arquivos(self._page).pick_files(
            dialog_title="Escolha o PDF do boleto",
            allowed_extensions=["pdf"],
            file_type=ft.FilePickerFileType.CUSTOM,
            with_data=self._page.web,
        )
        if not arquivos:
            return
        try:
            lido = ler_boleto(await ler_pdf_escolhido(arquivos[0]))
        except Exception:
            lido = None
        if lido is None:
            avisar(self._page, "Não encontrei a linha digitável nesse PDF. Confira se é um boleto.", erro=True)
            return
        descricao = lido.beneficiario or "Boleto"
        sugestao = RepositorioMovimentacoes(self.con).sugestao(descricao) or {}
        inicial = Movimentacao(
            tipo="despesa",
            valor=lido.valor or 0,
            data=(lido.vencimento or date.today()).isoformat(),
            conta_id=sugestao.get("conta_id") or contas[0].id,
            descricao=descricao,
            categoria_id=sugestao.get("categoria_id") if sugestao.get("tipo") == "despesa" else None,
            metodo="boleto",
        )
        FormularioMovimentacao(self._page, self.con, self.terminou, inicial=inicial).abrir()
        partes = [formatar(lido.valor) if lido.valor else "sem valor", f"vence {formatar_data(lido.vencimento)}" if lido.vencimento else ""]
        avisar(self._page, "Boleto lido: " + ", ".join(p for p in partes if p))
