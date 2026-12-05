from datetime import date, datetime
from typing import Callable

import flet as ft

from oinc.telas.tema import COR_DESPESA, COR_RECEITA, RAIO
from oinc.util import formatar_data, nome_mes, para_data, somar_meses

CORES = {
    "#E88AA8": "Rosa",
    "#F29A7E": "Coral",
    "#F5B66B": "Laranja",
    "#EBC860": "Amarelo",
    "#7CC79A": "Verde",
    "#6CCBB8": "Menta",
    "#7DB4E6": "Azul",
    "#8FA6B8": "Azul acinzentado",
    "#A89BE6": "Lilas",
    "#C58BD9": "Roxo",
    "#C49A84": "Marrom",
    "#A8A0A6": "Cinza",
}


def avisar(page: ft.Page, texto: str, erro: bool = False) -> None:
    page.show_dialog(
        ft.SnackBar(
            ft.Text(texto),
            bgcolor=ft.Colors.ERROR_CONTAINER if erro else None,
        )
    )


def confirmar(page: ft.Page, titulo: str, texto: str, ao_confirmar: Callable[[], None]) -> None:
    def sim(_):
        page.pop_dialog()
        ao_confirmar()

    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text(titulo),
            content=ft.Text(texto),
            actions=[
                ft.TextButton("Cancelar", on_click=lambda _: page.pop_dialog()),
                ft.FilledButton("Excluir", on_click=sim),
            ],
        )
    )


def titulo(texto: str) -> ft.Text:
    return ft.Text(texto, size=24, weight=ft.FontWeight.BOLD)


def vazio(texto: str, detalhe: str = "") -> ft.Container:
    return ft.Container(
        ft.Column(
            [
                ft.Image(src="mascote.svg", width=96, height=96),
                ft.Text(texto, size=16, weight=ft.FontWeight.W_500, text_align=ft.TextAlign.CENTER),
                ft.Text(detalhe, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER, visible=bool(detalhe)),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
        ),
        padding=24,
        alignment=ft.Alignment.CENTER,
    )


def cartao(conteudo: ft.Control, **kwargs) -> ft.Container:
    return ft.Container(
        conteudo,
        padding=16,
        border_radius=RAIO,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        **kwargs,
    )


def destaque(rotulo: str, valor: str, fundo: str, texto: str, icone=None) -> ft.Container:
    return ft.Container(
        ft.Column(
            [
                ft.Row(
                    [ft.Icon(icone, size=18, color=texto), ft.Text(rotulo, color=texto)] if icone else [ft.Text(rotulo, color=texto)],
                    spacing=6,
                ),
                ft.Text(valor, size=22, weight=ft.FontWeight.BOLD, color=ft.Colors.ON_SURFACE),
            ],
            spacing=4,
        ),
        padding=16,
        border_radius=RAIO,
        bgcolor=fundo,
    )


def etiqueta(texto: str, cor: str) -> ft.Container:
    return ft.Container(
        ft.Text(texto, size=12, color=ft.Colors.ON_SURFACE, weight=ft.FontWeight.W_500),
        bgcolor=ft.Colors.with_opacity(0.22, cor),
        border_radius=20,
        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
    )


class SeletorMes(ft.Row):
    def __init__(self, ao_mudar: Callable[[int, int], None]):
        hoje = date.today()
        self.ano, self.mes = hoje.year, hoje.month
        self.ao_mudar = ao_mudar
        self.rotulo = ft.Text(nome_mes(self.ano, self.mes), size=16, weight=ft.FontWeight.W_500)
        super().__init__(
            controls=[
                ft.IconButton(ft.Icons.CHEVRON_LEFT, tooltip="Mes anterior", on_click=lambda _: self.mover(-1)),
                ft.Container(self.rotulo, width=170, alignment=ft.Alignment.CENTER),
                ft.IconButton(ft.Icons.CHEVRON_RIGHT, tooltip="Proximo mes", on_click=lambda _: self.mover(1)),
            ],
            spacing=0,
        )

    def mover(self, quantidade: int) -> None:
        self.ano, self.mes = somar_meses(self.ano, self.mes, quantidade)
        self.rotulo.value = nome_mes(self.ano, self.mes)
        self.ao_mudar(self.ano, self.mes)


class CampoData(ft.TextField):
    def __init__(self, page: ft.Page, valor: date | None = None, **kwargs):
        self._page = page
        super().__init__(
            label="Data",
            value=formatar_data(valor or date.today()),
            hint_text="dd/mm/aaaa",
            suffix=ft.IconButton(ft.Icons.CALENDAR_MONTH, on_click=self.abrir_calendario),
            **kwargs,
        )

    def abrir_calendario(self, _):
        try:
            atual = para_data(self.value)
        except ValueError:
            atual = date.today()

        def escolher(e):
            if e.control.value:
                self.value = formatar_data(e.control.value.date() if isinstance(e.control.value, datetime) else e.control.value)
                self.error = None
                self.update()

        self._page.show_dialog(
            ft.DatePicker(
                value=datetime(atual.year, atual.month, atual.day),
                first_date=datetime(2000, 1, 1),
                last_date=datetime(2100, 12, 31),
                on_change=escolher,
            )
        )

    def data_iso(self) -> str:
        return para_data(self.value).isoformat()
