import flet as ft

ROSA = "#F4A9BB"
ROSA_FORTE = "#D9577A"
AMEIXA = "#3B2232"
MENTA = "#2FA37A"
CORAL = "#E5654B"
MOEDA = "#F2C14E"
CREME = "#FFF7F2"


def tema_claro() -> ft.Theme:
    return ft.Theme(
        color_scheme_seed=ROSA_FORTE,
        color_scheme=ft.ColorScheme(
            primary=ROSA_FORTE,
            on_primary="#FFFFFF",
            primary_container="#FFE3EA",
            on_primary_container=AMEIXA,
            secondary=ROSA,
            tertiary=MOEDA,
            error=CORAL,
            surface=CREME,
            on_surface=AMEIXA,
            on_surface_variant="#7A5F6C",
            surface_container_low="#FFFFFF",
            outline_variant="#F1D5DD",
        ),
    )


def tema_escuro() -> ft.Theme:
    return ft.Theme(
        color_scheme_seed=ROSA_FORTE,
        color_scheme=ft.ColorScheme(
            primary=ROSA,
            on_primary=AMEIXA,
            primary_container="#6E3249",
            on_primary_container="#FFE3EA",
            secondary=ROSA_FORTE,
            tertiary=MOEDA,
            error="#F08A73",
            surface="#1F1219",
            on_surface="#F6E7EC",
            on_surface_variant="#C9AEBB",
            surface_container_low=AMEIXA,
            outline_variant="#4E3342",
        ),
    )
