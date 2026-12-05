import flet as ft

ROSA = "#F4A9BB"
ROSA_FORTE = "#D9577A"
AMEIXA = "#3B2232"
MOEDA = "#F2C14E"
RAIO = 18

COR_RECEITA = ft.Colors.SECONDARY
COR_DESPESA = ft.Colors.ERROR
COR_SALDO = ft.Colors.PRIMARY


def tema_claro() -> ft.Theme:
    return ft.Theme(
        color_scheme_seed=ROSA_FORTE,
        color_scheme=ft.ColorScheme(
            primary=ROSA_FORTE,
            on_primary="#FFFFFF",
            primary_container="#FBD9E2",
            on_primary_container="#8A4A60",
            secondary="#2E8A63",
            on_secondary="#FFFFFF",
            secondary_container="#CFEFE0",
            on_secondary_container="#2E6B52",
            tertiary="#B8860B",
            tertiary_container="#FFF0C2",
            on_tertiary_container="#7A5A08",
            error="#D2553F",
            on_error="#FFFFFF",
            error_container="#FFDCCF",
            on_error_container="#8F4630",
            surface="#FFF2E8",
            on_surface=AMEIXA,
            on_surface_variant="#8B7380",
            surface_container_lowest="#FFFFFF",
            surface_container_low="#FFFFFF",
            surface_container="#FFF1E8",
            surface_container_high="#FFFFFF",
            surface_container_highest="#F6E9EE",
            outline="#D9C6CE",
            outline_variant="#F1E3E8",
            inverse_surface=AMEIXA,
            on_inverse_surface="#FFF2E8",
        ),
    )


def tema_escuro() -> ft.Theme:
    return ft.Theme(
        color_scheme_seed=ROSA_FORTE,
        color_scheme=ft.ColorScheme(
            primary=ROSA,
            on_primary="#2A1520",
            primary_container="#4A2634",
            on_primary_container="#F7C6D4",
            secondary="#8FDDB8",
            on_secondary="#0F2A1E",
            secondary_container="#1F3D31",
            on_secondary_container="#A6E3C6",
            tertiary=MOEDA,
            tertiary_container="#4A3A12",
            on_tertiary_container="#FBE3A1",
            error="#F59A85",
            on_error="#3A140B",
            error_container="#4A2A22",
            on_error_container="#FFC2AE",
            surface="#1C1519",
            on_surface="#F6E9EE",
            on_surface_variant="#B9A3AE",
            surface_container_lowest="#181216",
            surface_container_low="#2A2026",
            surface_container="#251C21",
            surface_container_high="#30252C",
            surface_container_highest="#3A2D35",
            outline="#5A4651",
            outline_variant="#3A2D35",
            inverse_surface="#F6E9EE",
            on_inverse_surface="#1C1519",
        ),
    )
