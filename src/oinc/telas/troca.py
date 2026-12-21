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
from oinc.telas.tema import FONTE_BOLD, FONTE_SEMI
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


def bolha(icone) -> ft.Container:
    return ft.Container(
        ft.Icon(icone, color=ft.Colors.ON_PRIMARY_CONTAINER, size=20),
        width=40,
        height=40,
        border_radius=13,
        bgcolor=ft.Colors.PRIMARY_CONTAINER,
        alignment=ft.Alignment.CENTER,
    )


def opcao(icone, nome: str, detalhe: str, acao) -> ft.Container:
    return ft.Container(
        ft.Row(
            [
                bolha(icone),
                ft.Column(
                    [
                        ft.Text(nome, font_family=FONTE_SEMI, size=15),
                        ft.Text(detalhe, size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ],
                    spacing=1,
                    expand=True,
                ),
                ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color=ft.Colors.ON_SURFACE_VARIANT),
            ],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(horizontal=4, vertical=10),
        border_radius=12,
        ink=True,
        on_click=acao,
    )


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
        self.de = CampoData(page, inicio, col={"xs": 6})
        self.ate = CampoData(page, fim, col={"xs": 6})
        self.de.label, self.ate.label = "De", "Até"
        self.atalho = "mes"
        self.escolha_periodo = ft.Dropdown(
            label="Período",
            options=[ft.DropdownOption(key=chave, text=texto) for chave, texto in ATALHOS] + [ft.DropdownOption(key="datas", text="Escolher datas")],
            value="mes",
            dense=True,
            expand=True,
            on_select=lambda e: self.mudar_atalho(e.control.value),
        )
        self.datas = ft.ResponsiveRow([self.de, self.ate], spacing=12, run_spacing=12, visible=False)
        self.numeros = ft.Text(size=12, color=ft.Colors.ON_PRIMARY_CONTAINER)
        aviso = ft.Container(
            ft.Row(
                [
                    ft.Icon(ft.Icons.LOCK_ROUNDED, color=ft.Colors.ON_PRIMARY_CONTAINER, size=26),
                    ft.Column(
                        [
                            ft.Text("Seus dados ficam só neste aparelho", font_family=FONTE_BOLD, color=ft.Colors.ON_PRIMARY_CONTAINER),
                            self.numeros,
                        ],
                        spacing=2,
                        expand=True,
                    ),
                ],
                spacing=14,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            padding=16,
            border_radius=18,
            bgcolor=ft.Colors.PRIMARY_CONTAINER,
            tooltip=f"Arquivo dos dados: {caminho_banco()}",
        )
        levar = cartao(
            ft.Column(
                [
                    ft.Row([bolha(ft.Icons.SYNC_ALT_ROUNDED), ft.Text("Levar para outro aparelho", size=16, font_family=FONTE_BOLD, expand=True)], spacing=12),
                    ft.Text("Exporte aqui e importe o arquivo no outro aparelho. Nada se repete.", size=12, color=ft.Colors.ON_SURFACE_VARIANT),
                    ft.Row([self.escolha_periodo]),
                    self.datas,
                    ft.Row(
                        [
                            ft.FilledButton("Exportar", icon=ft.Icons.SAVE_ALT_ROUNDED, on_click=self.exportar, expand=True),
                            ft.OutlinedButton("Importar", icon=ft.Icons.FOLDER_OPEN_ROUNDED, on_click=self.importar, expand=True),
                        ],
                        spacing=10,
                    ),
                ],
                spacing=12,
            ),
            col={"md": 6},
        )
        trazer = cartao(
            ft.Column(
                [
                    ft.Row([bolha(ft.Icons.ACCOUNT_BALANCE_ROUNDED), ft.Text("Trazer do banco", size=16, font_family=FONTE_BOLD, expand=True)], spacing=12),
                    opcao(ft.Icons.RECEIPT_LONG_ROUNDED, "Extrato ou fatura", "PDF ou CSV. Você revisa antes de salvar", self.extratos),
                    ft.Divider(height=1),
                    opcao(ft.Icons.QR_CODE_2_ROUNDED, "Boleto", "Lê valor, vencimento e quem cobra", self.boleto),
                ],
                spacing=8,
            ),
            col={"md": 6},
        )
        self.controls = [
            titulo("Dados"),
            aviso,
            ft.ResponsiveRow([levar, trazer], spacing=12, run_spacing=12, vertical_alignment=ft.CrossAxisAlignment.START),
        ]

    def recarregar(self) -> None:
        def contar(tabela):
            return self.con.execute(f"SELECT COUNT(*) FROM {tabela} WHERE excluido = 0").fetchone()[0]

        movs, contas, cofrinhos = contar("movimentacao"), contar("conta"), contar("cofrinho")
        self.numeros.value = (
            f"{movs} {'lançamento' if movs == 1 else 'lançamentos'}, {contas} {'conta' if contas == 1 else 'contas'} "
            f"e {cofrinhos} {'cofrinho' if cofrinhos == 1 else 'cofrinhos'}, sem internet nem nuvem"
        )

    def mudar_atalho(self, chave: str) -> None:
        self.atalho = chave
        self.datas.visible = chave == "datas"
        inicio, fim = periodo_rapido(chave)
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
        celular = self._page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.IOS)
        if caminho and not self._page.web and not celular:
            try:
                arquivo = Path(caminho)
                if not arquivo.exists() or arquivo.stat().st_size == 0:
                    arquivo.write_bytes(conteudo)
            except OSError:
                avisar(self._page, "Não consegui salvar o arquivo.", erro=True)
                return
        total = len(dados["tabelas"]["movimentacao"])
        destino = Path(caminho).name if caminho and not celular else nome
        avisar(self._page, f"Exportei {total} {'lançamento' if total == 1 else 'lançamentos'} para {destino}")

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
