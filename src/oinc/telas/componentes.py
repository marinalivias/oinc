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


ESTILO_TOAST = {
    "sucesso": (ft.Icons.CHECK_ROUNDED, ft.Colors.SECONDARY_CONTAINER, ft.Colors.ON_SECONDARY_CONTAINER),
    "aviso": (ft.Icons.NOTIFICATIONS_ROUNDED, ft.Colors.PRIMARY_CONTAINER, ft.Colors.ON_PRIMARY_CONTAINER),
    "urgente": (ft.Icons.PRIORITY_HIGH_ROUNDED, ft.Colors.ERROR_CONTAINER, ft.Colors.ON_ERROR_CONTAINER),
}
FORA = ft.Offset(1.2, 0)


class Notificador:
    def __init__(self, page: ft.Page):
        self.page = page
        self.pilha = ft.Column(spacing=10, tight=True, horizontal_alignment=ft.CrossAxisAlignment.END)
        estreito = COMPACTO["ativo"]
        self.area = ft.Container(self.pilha, bottom=96 if estreito else 20, right=12 if estreito else 20, left=12 if estreito else None)
        page.overlay.append(self.area)

    def mostrar(self, titulo: str, texto: str | None = None, tipo: str = "sucesso", segundos: float = 3.5, ao_clicar=None) -> None:
        icone, fundo, cor = ESTILO_TOAST.get(tipo, ESTILO_TOAST["sucesso"])
        textos = [ft.Text(titulo, font_family=FONTE_SEMI, size=14, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS)]
        if texto:
            textos.append(ft.Text(texto, size=12, color=ft.Colors.ON_SURFACE_VARIANT, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS))
        cartao = ft.Container(
            padding=ft.Padding.only(left=12, right=4, top=10, bottom=10),
            width=None if COMPACTO["ativo"] else 340,
            border_radius=RAIO,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            border=BORDA,
            shadow=SOMBRA,
            offset=FORA,
            opacity=0,
            animate_offset=ft.Animation(320, ft.AnimationCurve.EASE_OUT_CUBIC),
            animate_opacity=ft.Animation(220, ft.AnimationCurve.EASE_OUT),
        )

        def clicar(_):
            self.fechar(cartao)
            if ao_clicar:
                ao_clicar()

        cartao.content = ft.Row(
            [
                ft.Container(ft.Icon(icone, size=18, color=cor), width=34, height=34, border_radius=12, bgcolor=fundo, alignment=ft.Alignment.CENTER),
                ft.Column(textos, spacing=1, tight=True, expand=True),
                ft.IconButton(ft.Icons.CLOSE_ROUNDED, icon_size=16, tooltip="Fechar", on_click=lambda _: self.fechar(cartao)),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        if ao_clicar:
            cartao.on_click = clicar
            cartao.ink = True
        while len(self.pilha.controls) >= 3:
            self.pilha.controls.pop(0)
        self.pilha.controls.append(cartao)
        self.page.update()
        self.page.run_task(self._ciclo, cartao, segundos)

    async def _ciclo(self, cartao: ft.Container, segundos: float) -> None:
        import asyncio

        await asyncio.sleep(0.03)
        cartao.offset, cartao.opacity = ft.Offset(0, 0), 1
        self.page.update()
        await asyncio.sleep(segundos)
        self.fechar(cartao)

    def fechar(self, cartao: ft.Container) -> None:
        if cartao not in self.pilha.controls or cartao.opacity == 0:
            return
        cartao.offset, cartao.opacity = FORA, 0
        self.page.update()
        self.page.run_task(self._remover, cartao)

    async def _remover(self, cartao: ft.Container) -> None:
        import asyncio

        await asyncio.sleep(0.35)
        if cartao in self.pilha.controls:
            self.pilha.controls.remove(cartao)
            self.page.update()


NOTIFICADORES: dict[int, Notificador] = {}


def notificar(page: ft.Page, titulo: str, texto: str | None = None, tipo: str = "sucesso", segundos: float = 3.5, ao_clicar=None) -> None:
    notificador = NOTIFICADORES.get(id(page))
    if notificador is None or notificador.page is not page:
        notificador = NOTIFICADORES[id(page)] = Notificador(page)
    notificador.mostrar(titulo, texto, tipo, segundos, ao_clicar)


def avisar(page: ft.Page, texto: str, erro: bool = False, titulo_aviso: str | None = None) -> None:
    if not erro:
        notificar(page, texto)
        return
    page.show_dialog(
        janela_dialogo(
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
        janela_dialogo(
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
        janela_dialogo(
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


BORDA = ft.Border.all(1, ft.Colors.OUTLINE_VARIANT)
BORDA_ACESA = ft.Border.all(1, ft.Colors.with_opacity(0.35, ft.Colors.PRIMARY))
SOMBRA = [ft.BoxShadow(blur_radius=24, spread_radius=-8, offset=ft.Offset(0, 10), color=ft.Colors.with_opacity(0.35, ft.Colors.SHADOW))]


RAIO_LUZ = 240


def vivo(container: ft.Container, borda: bool = True) -> ft.Container:
    if container.content is None:
        return container
    luz = ft.Container(
        width=RAIO_LUZ * 2,
        height=RAIO_LUZ * 2,
        left=-RAIO_LUZ * 2,
        top=-RAIO_LUZ * 2,
        border_radius=RAIO_LUZ,
        gradient=ft.RadialGradient(
            colors=[
                ft.Colors.with_opacity(0.11, ft.Colors.PRIMARY),
                ft.Colors.with_opacity(0.06, ft.Colors.PRIMARY),
                ft.Colors.with_opacity(0.02, ft.Colors.PRIMARY),
                ft.Colors.with_opacity(0.0, ft.Colors.PRIMARY),
            ],
            stops=[0.0, 0.35, 0.7, 1.0],
        ),
        opacity=0,
        ignore_interactions=True,
        animate_opacity=ft.Animation(380, ft.AnimationCurve.EASE_OUT),
        animate_position=ft.Animation(260, ft.AnimationCurve.EASE_OUT_CUBIC),
    )
    interno = ft.Container(container.content, padding=container.padding)
    container.padding = 0
    container.clip_behavior = ft.ClipBehavior.ANTI_ALIAS
    container.animate = ft.Animation(220, ft.AnimationCurve.EASE_OUT)
    container.animate_scale = ft.Animation(220, ft.AnimationCurve.EASE_OUT_CUBIC)

    def mover(e) -> None:
        if e.local_position is None:
            return
        luz.left = e.local_position.x - RAIO_LUZ
        luz.top = e.local_position.y - RAIO_LUZ
        luz.update()

    def entrar(e) -> None:
        if e.local_position is not None:
            luz.left = e.local_position.x - RAIO_LUZ
            luz.top = e.local_position.y - RAIO_LUZ
        luz.opacity = 1
        container.scale = 1.015
        container.shadow = SOMBRA
        if borda:
            container.border = BORDA_ACESA
        container.update()

    def sair(_) -> None:
        luz.opacity = 0
        container.scale = 1
        container.shadow = None
        if borda:
            container.border = BORDA
        container.update()

    clique = container.on_click
    container.on_click = None
    container.content = ft.GestureDetector(
        content=ft.Stack(
            [luz, interno],
            fit=ft.StackFit.EXPAND if container.height else ft.StackFit.LOOSE,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
        ),
        hover_interval=30,
        mouse_cursor=ft.MouseCursor.CLICK if clique else None,
        on_tap=clique,
        on_enter=entrar,
        on_hover=mover,
        on_exit=sair,
    )
    return container


def cartao(conteudo: ft.Control, padding=16, **kwargs) -> ft.Container:
    return vivo(
        ft.Container(
            conteudo,
            padding=padding,
            border_radius=RAIO,
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            border=BORDA,
            **kwargs,
        )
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


def seletor_arquivos(page: ft.Page) -> ft.FilePicker:
    seletor = next((s for s in page.services if isinstance(s, ft.FilePicker)), None)
    if seletor is None:
        seletor = ft.FilePicker()
        page.services.append(seletor)
        page.update()
    return seletor


ALTURA_FILTRO = 44
COMPACTO = {"ativo": False}
MESES_CURTOS = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]


def compacto() -> bool:
    return COMPACTO["ativo"]


def janela_dialogo(**opcoes) -> ft.AlertDialog:
    if compacto():
        opcoes.setdefault("scrollable", True)
        opcoes.setdefault("inset_padding", ft.Padding.symmetric(horizontal=12, vertical=24))
        opcoes.setdefault("content_padding", ft.Padding.only(left=18, right=18, top=12, bottom=8))
        opcoes.setdefault("title_padding", ft.Padding.only(left=18, right=18, top=18))
        opcoes.setdefault("actions_padding", ft.Padding.only(left=12, right=12, bottom=12))
        titulo_dialogo = opcoes.get("title")
        if isinstance(titulo_dialogo, ft.Text) and not titulo_dialogo.size:
            titulo_dialogo.size = 20
    return ft.AlertDialog(**opcoes)


def par(*campos: ft.Control) -> ft.Control:
    if not compacto():
        return ft.Row(list(campos))
    linhas = []
    for campo in campos:
        campo.expand = True
        campo.width = None
        linhas.append(ft.Row([campo]))
    return ft.Column(linhas, spacing=14, tight=True)



def pilula(conteudo: ft.Control, **kwargs) -> ft.Container:
    return ft.Container(
        conteudo,
        height=ALTURA_FILTRO,
        padding=ft.Padding.symmetric(horizontal=2),
        border_radius=ALTURA_FILTRO,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
        border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
        **kwargs,
    )


def segmento(chave: str, texto: str) -> ft.Segment:
    return ft.Segment(
        chave,
        label=ft.Container(ft.Text(texto, no_wrap=True, text_align=ft.TextAlign.CENTER), width=len(texto) * 8 + 12, alignment=ft.Alignment.CENTER),
    )


def estilo_segmentos() -> ft.ButtonStyle:
    return ft.ButtonStyle(
        padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        visual_density=ft.VisualDensity.STANDARD,
    )


class Navegador(ft.Container):
    def __init__(self, ao_mover: Callable[[int], None], largura: int = 170, anterior: str = "Anterior", proximo: str = "Próximo", largo: bool = False):
        self.rotulo = ft.Text(size=15, font_family=FONTE_SEMI, text_align=ft.TextAlign.CENTER, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
        self.dica_anterior = ft.IconButton(ft.Icons.CHEVRON_LEFT_ROUNDED, icon_size=20, tooltip=anterior, on_click=lambda _: ao_mover(-1))
        self.dica_proximo = ft.IconButton(ft.Icons.CHEVRON_RIGHT_ROUNDED, icon_size=20, tooltip=proximo, on_click=lambda _: ao_mover(1))
        meio = ft.Container(self.rotulo, alignment=ft.Alignment.CENTER, expand=True) if largo else ft.Container(self.rotulo, width=largura, alignment=ft.Alignment.CENTER)
        conteudo = pilula(
            ft.Row(
                [self.dica_anterior, meio, self.dica_proximo],
                spacing=0,
                tight=not largo,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )
        super().__init__(conteudo, expand=largo)


class SeletorPeriodo(ft.Row):
    def __init__(self, ao_mudar: Callable[[int, int], None], modos: tuple[str, ...] = ("mes",)):
        hoje = date.today()
        self.ano, self.mes = hoje.year, hoje.month
        self.ao_mudar = ao_mudar
        self.modos = modos
        self.modo = ft.SegmentedButton(
            segments=[segmento(m, "Mês" if m == "mes" else "Ano") for m in modos],
            selected=[modos[0]],
            show_selected_icon=False,
            style=estilo_segmentos(),
            on_change=lambda _: self._trocar_modo(),
            visible=len(modos) > 1,
        )
        self.compacto = compacto()
        if self.compacto:
            self.modo.visible = False
            self.navegador = Navegador(self.mover, largo=True)
            self.hoje = ft.IconButton(ft.Icons.TODAY_ROUNDED, tooltip="Voltar para hoje", on_click=self.voltar, visible=False)
            self.botao_modo = ft.IconButton(ft.Icons.CALENDAR_MONTH_ROUNDED, on_click=self._alternar_modo, visible=len(modos) > 1)
            super().__init__(
                controls=[self.modo, self.navegador, self.hoje, self.botao_modo],
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        else:
            self.navegador = Navegador(self.mover, largura=170)
            self.hoje = ft.TextButton("Hoje", icon=ft.Icons.TODAY_ROUNDED, on_click=self.voltar, visible=False)
            super().__init__(
                controls=[self.modo, self.navegador, self.hoje],
                spacing=12,
                run_spacing=12,
                wrap=True,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        self._mostrar()

    def acoes(self, *controles: ft.Control) -> None:
        if self.compacto:
            self.controls.extend(controles)

    def _alternar_modo(self, _=None) -> None:
        outro = [m for m in self.modos if m != self.modo.selected[0]]
        if outro:
            self.modo.selected = [outro[0]]
            self._trocar_modo()

    def por_ano(self) -> bool:
        return self.modo.selected[0] == "ano"

    def usar_modo(self, modo: str) -> None:
        if modo in self.modos:
            self.modo.selected = [modo]
            self._mostrar()

    def _trocar_modo(self) -> None:
        self._mostrar()
        self.ao_mudar(self.ano, self.mes)

    def _mostrar(self) -> None:
        atual = date.today()
        if getattr(self, "compacto", False) and len(self.modos) > 1:
            ano = self.por_ano()
            self.botao_modo.icon = ft.Icons.CALENDAR_VIEW_MONTH_ROUNDED if ano else ft.Icons.CALENDAR_MONTH_ROUNDED
            self.botao_modo.tooltip = "Ver por mês" if ano else "Ver o ano todo"
        if self.por_ano():
            self.navegador.rotulo.value = str(self.ano)
            self.navegador.dica_anterior.tooltip, self.navegador.dica_proximo.tooltip = "Ano anterior", "Próximo ano"
            self.hoje.visible = self.ano != atual.year
        else:
            self.navegador.rotulo.value = f"{MESES_CURTOS[self.mes - 1]} {self.ano}" if getattr(self, "compacto", False) else nome_mes(self.ano, self.mes)
            self.navegador.dica_anterior.tooltip, self.navegador.dica_proximo.tooltip = "Mês anterior", "Próximo mês"
            self.hoje.visible = (self.ano, self.mes) != (atual.year, atual.month)

    def definir(self, ano: int, mes: int) -> None:
        self.ano, self.mes = ano, mes
        if self.por_ano() and "mes" in self.modos:
            self.modo.selected = ["mes"]
        self._mostrar()

    def voltar(self, _=None) -> None:
        atual = date.today()
        self.ano, self.mes = atual.year, atual.month
        self._mostrar()
        self.ao_mudar(self.ano, self.mes)

    def mover(self, quantidade: int) -> None:
        if self.por_ano():
            self.ano += quantidade
        else:
            self.ano, self.mes = somar_meses(self.ano, self.mes, quantidade)
        self._mostrar()
        self.ao_mudar(self.ano, self.mes)


SeletorMes = SeletorPeriodo


def linha_filtros(*controles: ft.Control) -> ft.Control:
    if compacto():
        return ft.Column(list(controles), spacing=8)
    return ft.Row(list(controles), spacing=12, run_spacing=12, wrap=True, vertical_alignment=ft.CrossAxisAlignment.CENTER)


def estilo_filtro() -> dict:
    return dict(
        border_radius=ALTURA_FILTRO,
        filled=True,
        fill_color=ft.Colors.SURFACE_CONTAINER_LOW,
        border_color=ft.Colors.OUTLINE_VARIANT,
        focused_border_color=ft.Colors.PRIMARY,
        text_size=14,
    )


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
    container.ink = True
    return vivo(container)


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


class Oculto(ft.Column):
    def __init__(self, conteudo: ft.Control, rotulo: str, icone=ft.Icons.TUNE_ROUNDED):
        self.icone = icone
        self.caixa = ft.Container(conteudo, visible=False, padding=ft.Padding.only(top=6))
        self.botao = ft.TextButton(
            rotulo,
            icon=icone,
            on_click=self.alternar,
            style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=6, vertical=0)),
        )
        super().__init__([self.botao, self.caixa], spacing=4, tight=True)

    def alternar(self, _):
        self.caixa.visible = not self.caixa.visible
        self.botao.icon = ft.Icons.EXPAND_LESS_ROUNDED if self.caixa.visible else self.icone
        self.update()


def linha_clicavel(conteudo: ft.Control, ao_clicar: Callable[[], None], dica: str | None = None) -> ft.Container:
    caixa = ft.Container(
        conteudo,
        padding=ft.Padding.symmetric(horizontal=4, vertical=3),
        border_radius=12,
        tooltip=dica,
        on_click=lambda _: ao_clicar(),
        animate=ft.Animation(160, ft.AnimationCurve.EASE_OUT),
    )

    def realcar(e) -> None:
        caixa.bgcolor = ft.Colors.with_opacity(0.07, ft.Colors.ON_SURFACE) if e.data in (True, "true") else None
        caixa.update()

    caixa.on_hover = realcar
    return caixa


def botao_inicio(ao_clicar: Callable[[], None]) -> ft.Container:
    return ft.Container(
        ft.TextButton(
            "Início",
            icon=ft.Icons.ARROW_BACK_ROUNDED,
            tooltip="Voltar para o Início",
            on_click=lambda _: ao_clicar(),
            style=ft.ButtonStyle(padding=ft.Padding.symmetric(horizontal=12, vertical=6), visual_density=ft.VisualDensity.COMPACT),
        ),
        alignment=ft.Alignment.CENTER_LEFT,
    )


def caixa_viva(*args, **kwargs) -> ft.Container:
    return vivo(ft.Container(*args, **kwargs), borda=False)


def rosca(fatias: list[tuple[int, str]], total: str, detalhe: str = "", tamanho: int = 210) -> ft.Control:
    import flet_charts as fc

    return ft.Stack(
        [
            fc.PieChart(
                sections=[fc.PieChartSection(valor, color=cor, radius=30) for valor, cor in fatias if valor > 0],
                center_space_radius=tamanho / 2 - 38,
                sections_space=2,
                start_degree_offset=-90,
            ),
            ft.Container(
                ft.Column(
                    [
                        ft.Text("Total", size=13, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Text(total, size=18, font_family=FONTE_BOLD),
                        ft.Text(detalhe, size=12, color=ft.Colors.ON_SURFACE_VARIANT, visible=bool(detalhe)),
                    ],
                    spacing=0,
                    tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                alignment=ft.Alignment.CENTER,
            ),
        ],
        width=tamanho,
        height=tamanho,
    )


def rosca_com_legenda(grafico: ft.Control, legenda: list[ft.Control]) -> ft.Container:
    return ft.Container(
        ft.ResponsiveRow(
            [
                ft.Container(grafico, alignment=ft.Alignment.CENTER, col={"xs": 12, "lg": 5}),
                ft.Container(ft.Column(legenda, spacing=12, tight=True), alignment=ft.Alignment.CENTER_LEFT, col={"xs": 12, "lg": 7}),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=16,
            run_spacing=12,
        ),
        alignment=ft.Alignment.CENTER,
        expand=True,
    )
