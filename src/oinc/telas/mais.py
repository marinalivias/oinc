import flet as ft

from oinc.telas.componentes import cartao, titulo
from oinc.telas.tema import FONTE_SEMI


class TelaMais(ft.Column):
    def __init__(self, itens: list[tuple[str, str, str, object]]):
        super().__init__(expand=True, spacing=12, scroll=ft.ScrollMode.AUTO)
        self.itens = itens

    def linha(self, icone, nome, detalhe: str, acao) -> ft.Container:
        icone = icone() if callable(icone) else icone
        nome = nome() if callable(nome) else nome
        return cartao(
            ft.Row(
                [
                    ft.Container(
                        ft.Icon(icone, color=ft.Colors.ON_PRIMARY_CONTAINER),
                        width=42,
                        height=42,
                        border_radius=14,
                        bgcolor=ft.Colors.PRIMARY_CONTAINER,
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Column(
                        [ft.Text(nome, size=16, font_family=FONTE_SEMI), ft.Text(detalhe, size=12, color=ft.Colors.ON_SURFACE_VARIANT)],
                        spacing=0,
                        expand=True,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color=ft.Colors.ON_SURFACE_VARIANT),
                ],
                spacing=14,
            ),
            padding=14,
            ink=True,
            on_click=lambda _: acao(),
        )

    def recarregar(self) -> None:
        self.controls = [titulo("Mais")] + [self.linha(*item) for item in self.itens]
