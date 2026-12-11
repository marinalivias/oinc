from pathlib import Path

import cairosvg

PASTA = Path(__file__).resolve().parent.parent / "src" / "assets"

ROSA = "#F4A9BB"
ROSA_MEDIO = "#E98AA3"
ROSA_ESCURO = "#B85671"
ROSA_FORTE = "#D9577A"
AMEIXA = "#3B2232"
MOEDA = "#F2C14E"
MOEDA_BORDA = "#C9971F"
RASTRO = "#E5B84A"

PORCO = f"""
<path d="M33 52 L38 32 L52 44 Z" fill="{ROSA_MEDIO}"/>
<path d="M87 52 L82 32 L68 44 Z" fill="{ROSA_MEDIO}"/>
<circle cx="60" cy="72" r="32" fill="{ROSA}"/>
<rect x="50" y="42" width="20" height="5" rx="2.5" fill="{ROSA_ESCURO}"/>
<path d="M41 66 q6 -6 12 0" fill="none" stroke="{AMEIXA}" stroke-width="3.5" stroke-linecap="round"/>
<circle cx="72" cy="65" r="4" fill="{AMEIXA}"/>
<circle cx="39" cy="79" r="4.5" fill="{ROSA_MEDIO}"/>
<circle cx="81" cy="79" r="4.5" fill="{ROSA_MEDIO}"/>
<ellipse cx="60" cy="83" rx="14" ry="10" fill="{ROSA_MEDIO}"/>
<ellipse cx="55" cy="83" rx="3" ry="4.2" fill="{ROSA_ESCURO}"/>
<ellipse cx="65" cy="83" rx="3" ry="4.2" fill="{ROSA_ESCURO}"/>
<path d="M55 4 v6 M60 1 v9 M65 4 v6" stroke="{RASTRO}" stroke-width="1.6" stroke-linecap="round" opacity="0.8"/>
<circle cx="60" cy="24" r="9" fill="{MOEDA}"/>
<circle cx="60" cy="24" r="5.5" fill="none" stroke="{MOEDA_BORDA}" stroke-width="1.4"/>
"""

CORPO = f"""
<path d="M33 52 L38 32 L52 44 Z" fill="{ROSA_MEDIO}"/>
<path d="M87 52 L82 32 L68 44 Z" fill="{ROSA_MEDIO}"/>
<circle cx="60" cy="72" r="32" fill="{ROSA}"/>
<rect x="50" y="42" width="20" height="5" rx="2.5" fill="{ROSA_ESCURO}"/>
<circle cx="39" cy="79" r="4.5" fill="{ROSA_MEDIO}"/>
<circle cx="81" cy="79" r="4.5" fill="{ROSA_MEDIO}"/>
<ellipse cx="60" cy="83" rx="14" ry="10" fill="{ROSA_MEDIO}"/>
<ellipse cx="55" cy="83" rx="3" ry="4.2" fill="{ROSA_ESCURO}"/>
<ellipse cx="65" cy="83" rx="3" ry="4.2" fill="{ROSA_ESCURO}"/>
"""

MOEDA_CAINDO = f"""
<path d="M55 4 v6 M60 1 v9 M65 4 v6" stroke="{RASTRO}" stroke-width="1.6" stroke-linecap="round" opacity="0.8"/>
<circle cx="60" cy="24" r="9" fill="{MOEDA}"/>
<circle cx="60" cy="24" r="5.5" fill="none" stroke="{MOEDA_BORDA}" stroke-width="1.4"/>
"""

PISCANDO = CORPO + f"""
<path d="M41 66 q6 -6 12 0" fill="none" stroke="{AMEIXA}" stroke-width="3.5" stroke-linecap="round"/>
<circle cx="72" cy="65" r="4" fill="{AMEIXA}"/>
"""

MOEDA_SOLTA = f"""
<circle cx="20" cy="20" r="18" fill="{MOEDA}"/>
<circle cx="20" cy="20" r="11" fill="none" stroke="{MOEDA_BORDA}" stroke-width="2.6"/>
"""

FELIZ = CORPO + MOEDA_CAINDO + f"""
<path d="M41 66 q6 -7 12 0 M67 66 q6 -7 12 0" fill="none" stroke="{AMEIXA}" stroke-width="3.5" stroke-linecap="round"/>
<path d="M52 96 q8 6 16 0" fill="none" stroke="{ROSA_ESCURO}" stroke-width="3" stroke-linecap="round"/>
"""

PREOCUPADO = CORPO + f"""
<circle cx="47" cy="66" r="4" fill="{AMEIXA}"/>
<circle cx="73" cy="66" r="4" fill="{AMEIXA}"/>
<path d="M40 60 l12 -4 M80 60 l-12 -4" stroke="{AMEIXA}" stroke-width="3" stroke-linecap="round"/>
<path d="M53 99 q7 -5 14 0" fill="none" stroke="{ROSA_ESCURO}" stroke-width="3" stroke-linecap="round"/>
<path d="M92 46 q-6 9 0 12 q6 -3 0 -12 Z" fill="#8FC3EB"/>
"""

DORMINDO = CORPO + f"""
<path d="M41 65 q6 6 12 0 M67 65 q6 6 12 0" fill="none" stroke="{AMEIXA}" stroke-width="3.5" stroke-linecap="round"/>
<path d="M84 20 h10 l-10 12 h10 M98 6 h7 l-7 9 h7" fill="none" stroke="{ROSA_ESCURO}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
"""

CONTORNO = f"""
<g fill="none" stroke="{ROSA_FORTE}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">
<path d="M33 52 L38 32 L52 44"/>
<path d="M87 52 L82 32 L68 44"/>
<circle cx="60" cy="72" r="32"/>
<path d="M41 66 q6 -6 12 0"/>
<ellipse cx="60" cy="84" rx="13" ry="9"/>
</g>
<circle cx="72" cy="65" r="4.5" fill="{ROSA_FORTE}"/>
<circle cx="60" cy="18" r="9" fill="{ROSA_FORTE}"/>
"""


def svg(conteudo: str, largura: int = 120, altura: int = 120) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura} {altura}" '
        f'width="{largura}" height="{altura}">{conteudo}</svg>\n'
    )


def com_fundo(cor: str, borda: str | None = None, margem: int = 6) -> str:
    traco = f' stroke="{borda}" stroke-width="1.5"' if borda else ""
    escala = (120 - 2 * margem) / 120
    return (
        f'<rect x="{margem}" y="{margem}" width="{120 - 2 * margem}" height="{120 - 2 * margem}" '
        f'rx="26" fill="{cor}"{traco}/>'
        f'<g transform="translate({margem} {margem}) scale({escala})">{PORCO}</g>'
    )


def so_porco(escala: float) -> str:
    return f'<g transform="translate({60 - 60 * escala:.2f} {60 - 52.5 * escala:.2f}) scale({escala})">{PORCO}</g>'


def logo(cor_texto: str, fundo: str | None = None) -> str:
    fundo_svg = f'<rect width="300" height="120" rx="24" fill="{fundo}"/>' if fundo else ""
    return svg(
        f'{fundo_svg}<g transform="translate(8 6) scale(0.9)">{PORCO}</g>'
        f'<text x="112" y="86" font-family="Nunito, Poppins, Arial, sans-serif" font-size="64" '
        f'font-weight="700" letter-spacing="-1" fill="{cor_texto}">oinc</text>',
        300,
        120,
    )


ARQUIVOS = {
    "icone.svg": svg(com_fundo("#FFFFFF", "#F1D5DD")),
    "icone_escuro.svg": svg(com_fundo(AMEIXA)),
    "icone_android.svg": svg(so_porco(0.64)),
    "contorno.svg": svg(CONTORNO),
    "mascote.svg": svg(PORCO),
    "mascote_feliz.svg": svg(FELIZ),
    "porco_sem_moeda.svg": svg(PISCANDO),
    "moeda.svg": svg(MOEDA_SOLTA, 40, 40),
    "mascote_preocupado.svg": svg(PREOCUPADO),
    "mascote_dormindo.svg": svg(DORMINDO),
    "logo.svg": logo(ROSA_FORTE),
    "logo_escuro.svg": logo(ROSA, AMEIXA),
}

PNGS = {
    "icon.png": ("icone.svg", 1024),
    "icon_android.png": ("icone_android.svg", 1024),
    "favicon.png": ("contorno.svg", 64),
}


ANDROID_RES = Path(__file__).resolve().parent.parent / "android" / "res"
DENSIDADES = {"mdpi": 24, "hdpi": 36, "xhdpi": 48, "xxhdpi": 72, "xxxhdpi": 96}


def icone_notificacao() -> None:
    import io

    from PIL import Image

    for densidade, tamanho in DENSIDADES.items():
        png = cairosvg.svg2png(bytestring=ARQUIVOS["contorno.svg"].encode(), output_width=tamanho, output_height=tamanho)
        alfa = Image.open(io.BytesIO(png)).convert("RGBA").getchannel("A")
        branco = Image.new("RGBA", alfa.size, (255, 255, 255, 0))
        branco.putalpha(alfa)
        pasta = ANDROID_RES / f"drawable-{densidade}"
        pasta.mkdir(parents=True, exist_ok=True)
        branco.save(pasta / "ic_stat_oinc.png")


WIDGET = Path(__file__).resolve().parent.parent / "android" / "oinc_widget" / "android" / "src" / "main" / "res" / "drawable-nodpi"


def imagem_widget() -> None:
    WIDGET.mkdir(parents=True, exist_ok=True)
    cairosvg.svg2png(bytestring=ARQUIVOS["mascote.svg"].encode(), write_to=str(WIDGET / "oinc_porco.png"), output_width=144, output_height=144)


def main() -> None:
    PASTA.mkdir(parents=True, exist_ok=True)
    for nome, conteudo in ARQUIVOS.items():
        (PASTA / nome).write_text(conteudo, encoding="utf-8")
    for nome, (origem, tamanho) in PNGS.items():
        cairosvg.svg2png(
            bytestring=ARQUIVOS[origem].encode(),
            write_to=str(PASTA / nome),
            output_width=tamanho,
            output_height=tamanho,
        )
    icone_notificacao()
    imagem_widget()
    print(f"Icones gerados em {PASTA} e {ANDROID_RES}")


if __name__ == "__main__":
    main()
