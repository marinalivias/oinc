from datetime import date, datetime, timedelta
from typing import Callable

import flet as ft
import flet_charts as fc

from oinc.telas.tema import COR_DESPESA, COR_RECEITA, FONTE_BOLD, FONTE_SEMI, RAIO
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
    "#A89BE6": "Lilás",
    "#C58BD9": "Roxo",
    "#C49A84": "Marrom",
    "#A8A0A6": "Cinza",
}


ICONES = {
    "sell_rounded": "Etiqueta",
    "home_rounded": "Casa",
    "key_rounded": "Chave",
    "receipt_rounded": "Conta",
    "build_rounded": "Ferramenta",
    "bolt_rounded": "Energia",
    "water_drop_rounded": "Água",
    "wifi_rounded": "Internet",
    "phone_iphone_rounded": "Celular",
    "restaurant_rounded": "Comida",
    "shopping_cart_rounded": "Mercado",
    "restaurant_menu_rounded": "Restaurante",
    "delivery_dining_rounded": "Delivery",
    "local_cafe_rounded": "Café",
    "directions_car_rounded": "Carro",
    "car_crash_rounded": "Seguro do carro",
    "description_rounded": "Documento",
    "credit_card_rounded": "Cartão",
    "undo_rounded": "Estorno",
    "laptop_rounded": "Computador",
    "family_restroom_rounded": "Família",
    "people_rounded": "Pessoas",
    "local_gas_station_rounded": "Combustível",
    "local_taxi_rounded": "Táxi",
    "directions_bus_rounded": "Ônibus",
    "flight_rounded": "Viagem",
    "favorite_rounded": "Saúde",
    "medication_rounded": "Remédio",
    "medical_services_rounded": "Consulta",
    "health_and_safety_rounded": "Plano",
    "fitness_center_rounded": "Academia",
    "spa_rounded": "Cuidados",
    "school_rounded": "Estudo",
    "lightbulb_rounded": "Ideia",
    "menu_book_rounded": "Livro",
    "celebration_rounded": "Festa",
    "park_rounded": "Passeio",
    "sports_esports_rounded": "Jogos",
    "subscriptions_rounded": "Assinatura",
    "shopping_bag_rounded": "Compras",
    "checkroom_rounded": "Roupas",
    "devices_rounded": "Eletrônicos",
    "pets_rounded": "Pets",
    "child_care_rounded": "Filhos",
    "card_giftcard_rounded": "Presente",
    "work_rounded": "Trabalho",
    "auto_awesome_rounded": "Extra",
    "trending_up_rounded": "Rendimento",
    "paid_rounded": "Dinheiro",
    "savings_rounded": "Cofrinho",
    "more_horiz_rounded": "Outros",
}


def icone(nome: str | None):
    return getattr(ft.Icons, (nome or "sell_rounded").upper(), ft.Icons.SELL_ROUNDED)


def bolinha(nome_icone: str | None, cor: str, tamanho: int = 38) -> ft.Container:
    return ft.Container(
        ft.Icon(icone(nome_icone), size=tamanho * 0.5, color=cor),
        width=tamanho,
        height=tamanho,
        border_radius=tamanho * 0.32,
        bgcolor=ft.Colors.with_opacity(0.2, cor),
        alignment=ft.Alignment.CENTER,
    )


def data_amigavel(iso: str) -> str:
    valor = date.fromisoformat(iso)
    hoje = date.today()
    if valor == hoje:
        return "Hoje"
    if valor == hoje - timedelta(days=1):
        return "Ontem"
    return formatar_data(valor)


def avisar(page: ft.Page, texto: str, erro: bool = False, titulo_aviso: str | None = None) -> None:
    if not erro:
        page.show_dialog(ft.SnackBar(ft.Text(texto)))
        return
    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            icon=ft.Icon(ft.Icons.ERROR_OUTLINE_ROUNDED, color=ft.Colors.ERROR, size=36),
            title=ft.Text(titulo_aviso or "Não deu para continuar", text_align=ft.TextAlign.CENTER),
            content=ft.Text(texto, text_align=ft.TextAlign.CENTER),
            actions=[ft.FilledButton("Entendi", on_click=lambda _: page.pop_dialog())],
            actions_alignment=ft.MainAxisAlignment.CENTER,
        )
    )


def informar(page: ft.Page, titulo_aviso: str, texto: str, icone_aviso=ft.Icons.INFO_OUTLINE_ROUNDED) -> None:
    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            icon=ft.Icon(icone_aviso, color=ft.Colors.PRIMARY, size=36),
            title=ft.Text(titulo_aviso, text_align=ft.TextAlign.CENTER),
            content=ft.Text(texto, text_align=ft.TextAlign.CENTER),
            actions=[ft.FilledButton("Ok", on_click=lambda _: page.pop_dialog())],
            actions_alignment=ft.MainAxisAlignment.CENTER,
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
    return ft.Text(texto, size=24, font_family=FONTE_BOLD)


def vazio(texto: str, detalhe: str = "") -> ft.Container:
    return ft.Container(
        ft.Column(
            [
                ft.Image(src="mascote.svg", width=96, height=96),
                ft.Text(texto, size=16, font_family=FONTE_SEMI, text_align=ft.TextAlign.CENTER),
                ft.Text(detalhe, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER, visible=bool(detalhe)),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
        ),
        padding=24,
        alignment=ft.Alignment.CENTER,
    )


def cartao(conteudo: ft.Control, padding=16, **kwargs) -> ft.Container:
    return ft.Container(
        conteudo,
        padding=padding,
        border_radius=RAIO,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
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
                ft.Text(valor, size=22, font_family=FONTE_BOLD, color=ft.Colors.ON_SURFACE),
            ],
            spacing=4,
        ),
        padding=16,
        border_radius=RAIO,
        bgcolor=fundo,
    )


def etiqueta(texto: str, cor: str) -> ft.Container:
    return ft.Container(
        ft.Text(texto, size=12, color=ft.Colors.ON_SURFACE, font_family=FONTE_SEMI),
        bgcolor=ft.Colors.with_opacity(0.22, cor),
        border_radius=20,
        padding=ft.Padding.symmetric(horizontal=10, vertical=4),
    )


class SeletorMes(ft.Row):
    def __init__(self, ao_mudar: Callable[[int, int], None]):
        hoje = date.today()
        self.ano, self.mes = hoje.year, hoje.month
        self.ao_mudar = ao_mudar
        self.rotulo = ft.Text(nome_mes(self.ano, self.mes), size=16, font_family=FONTE_SEMI)
        self.hoje = ft.TextButton("Voltar para hoje", icon=ft.Icons.TODAY_ROUNDED, on_click=self.voltar, visible=False)
        super().__init__(
            controls=[
                ft.IconButton(ft.Icons.CHEVRON_LEFT, tooltip="Mês anterior", on_click=lambda _: self.mover(-1)),
                ft.Container(self.rotulo, width=170, alignment=ft.Alignment.CENTER),
                ft.IconButton(ft.Icons.CHEVRON_RIGHT, tooltip="Próximo mês", on_click=lambda _: self.mover(1)),
                self.hoje,
            ],
            spacing=0,
        )

    def definir(self, ano: int, mes: int) -> None:
        self.ano, self.mes = ano, mes
        self.rotulo.value = nome_mes(ano, mes)
        atual = date.today()
        self.hoje.visible = (ano, mes) != (atual.year, atual.month)

    def voltar(self, _=None) -> None:
        atual = date.today()
        self.definir(atual.year, atual.month)
        self.ao_mudar(self.ano, self.mes)

    def mover(self, quantidade: int) -> None:
        self.definir(*somar_meses(self.ano, self.mes, quantidade))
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


def estilo_tooltip() -> ft.TextStyle:
    return ft.TextStyle(color=ft.Colors.ON_INVERSE_SURFACE, size=12, font_family=FONTE_SEMI)


def tooltip_barras():
    return fc.BarChartTooltip(bgcolor=ft.Colors.INVERSE_SURFACE, border_radius=10, padding=ft.Padding.symmetric(horizontal=10, vertical=6), fit_inside_horizontally=True, fit_inside_vertically=True)


def tooltip_linhas():
    return fc.LineChartTooltip(bgcolor=ft.Colors.INVERSE_SURFACE, border_radius=10, padding=ft.Padding.symmetric(horizontal=10, vertical=6), fit_inside_horizontally=True, fit_inside_vertically=True)


def texto_destacado(texto: str, destaque: str | None, cor: str | None, **kwargs) -> ft.Text:
    if not destaque or destaque not in texto:
        return ft.Text(texto, **kwargs)
    antes, _, depois = texto.partition(destaque)
    return ft.Text(
        spans=[
            ft.TextSpan(antes),
            ft.TextSpan(
                destaque,
                style=ft.TextStyle(
                    color=cor or ft.Colors.PRIMARY,
                    font_family=FONTE_BOLD,
                    bgcolor=ft.Colors.with_opacity(0.16, cor or ft.Colors.PRIMARY),
                ),
            ),
            ft.TextSpan(depois),
        ],
        **kwargs,
    )


def realce(container: ft.Container) -> ft.Container:
    borda_normal = container.border
    container.animate_scale = ft.Animation(180, ft.AnimationCurve.EASE_OUT)
    container.animate = ft.Animation(180, ft.AnimationCurve.EASE_OUT)

    def passar(e):
        dentro = str(e.data).lower() == "true"
        container.scale = 1.015 if dentro else 1
        container.border = ft.Border.all(1.5, ft.Colors.PRIMARY) if dentro else borda_normal
        container.update()

    container.on_hover = passar
    return container


class ComoFunciona(ft.Column):
    def __init__(self, texto: str | ft.Text = "", rotulo: str = "Como funciona?"):
        self.texto = texto if isinstance(texto, ft.Text) else ft.Text(texto)
        self.texto.size = 12
        self.texto.color = ft.Colors.ON_SURFACE_VARIANT
        self.caixa = ft.Container(
            self.texto,
            visible=False,
            bgcolor=ft.Colors.with_opacity(0.06, ft.Colors.PRIMARY),
            border_radius=12,
            padding=12,
            animate_opacity=ft.Animation(220, ft.AnimationCurve.EASE_OUT),
        )
        self.botao = ft.TextButton(
            rotulo,
            icon=ft.Icons.HELP_OUTLINE_ROUNDED,
            on_click=self.alternar,
            style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=6, vertical=0)),
        )
        super().__init__([self.botao, self.caixa], spacing=4, tight=True)

    def alternar(self, _):
        self.caixa.visible = not self.caixa.visible
        self.botao.icon = ft.Icons.EXPAND_LESS_ROUNDED if self.caixa.visible else ft.Icons.HELP_OUTLINE_ROUNDED
        self.update()
