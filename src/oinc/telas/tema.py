import flet as ft

ROSA = "#F4A9BB"
ROSA_FORTE = "#D9577A"
AMEIXA = "#3B2232"
MOEDA = "#F2C14E"
FUNDO_CLARO = "#FFF2E8"
FUNDO_ESCURO = "#1C1519"
RAIO = 18

FONTE = "Nunito"
FONTE_SEMI = "NunitoSemiBold"
FONTE_BOLD = "NunitoBold"
FONTE_BLACK = "NunitoBlack"

FONTES = {
    FONTE: "fonts/nunito-400.ttf",
    FONTE_SEMI: "fonts/nunito-600.ttf",
    FONTE_BOLD: "fonts/nunito-700.ttf",
    FONTE_BLACK: "fonts/nunito-800.ttf",
}

COR_RECEITA = ft.Colors.SECONDARY
COR_DESPESA = ft.Colors.ERROR
COR_SALDO = ft.Colors.PRIMARY


def textos() -> ft.TextTheme:
    semi = ft.TextStyle(font_family=FONTE_SEMI)
    bold = ft.TextStyle(font_family=FONTE_BOLD)
    return ft.TextTheme(
        title_large=bold,
        title_medium=semi,
        title_small=semi,
        headline_small=bold,
        label_large=semi,
        label_medium=semi,
    )


def tema_claro() -> ft.Theme:
    return ft.Theme(
        font_family=FONTE,
        text_theme=textos(),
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
            surface=FUNDO_CLARO,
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
        font_family=FONTE,
        text_theme=textos(),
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
            surface=FUNDO_ESCURO,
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
