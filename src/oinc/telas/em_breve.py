import flet as ft

from oinc.telas.componentes import titulo
from oinc.telas.tema import FONTE_BLACK


class TelaEmBreve(ft.Column):
    def __init__(self, nome: str, texto: str, mascote: str = "mascote.svg"):
        super().__init__(expand=True, spacing=16)
        self.controls = [
            titulo(nome),
            ft.Container(
                ft.Column(
                    [
                        ft.Image(src=mascote, width=140, height=140),
                        ft.Text("Em breve", size=22, font_family=FONTE_BLACK),
                        ft.Text(texto, color=ft.Colors.ON_SURFACE_VARIANT, text_align=ft.TextAlign.CENTER, width=380),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=8,
                ),
                alignment=ft.Alignment.CENTER,
                expand=True,
            ),
        ]

    def recarregar(self) -> None:
        pass
