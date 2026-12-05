import hashlib
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

MESES_ABREV = {
    "JAN": 1, "FEV": 2, "MAR": 3, "ABR": 4, "MAI": 5, "JUN": 6,
    "JUL": 7, "AGO": 8, "SET": 9, "OUT": 10, "NOV": 11, "DEZ": 12,
}
VALOR_FIM = re.compile(r"(-?\s?\d{1,3}(?:\.\d{3})*,\d{2})\s*$")
DATA_NU = re.compile(r"^(\d{2}) ([A-Z]{3}) (\d{4})\b")
DATA_MP = re.compile(r"\b(\d{2})-(\d{2})-(\d{4})\b")
LINHA_MP = re.compile(r"(\d{9,15})\s+R\$\s*(-?[\d.]+,\d{2})\s+R\$\s*(-?[\d.]+,\d{2})")


@dataclass
class Transacao:
    banco: str
    data: date
    descricao: str
    valor: int
    origem_id: str
    detalhe: str = ""


def texto_pdf(caminho: Path) -> str:
    if shutil.which("pdftotext"):
        return subprocess.run(
            ["pdftotext", "-layout", str(caminho), "-"], capture_output=True, text=True, check=True
        ).stdout
    from pypdf import PdfReader

    return "\n".join(p.extract_text(extraction_mode="layout") for p in PdfReader(str(caminho)).pages)


def centavos(texto: str) -> int:
    limpo = texto.replace(" ", "").replace(".", "").replace(",", "")
    return int(limpo)


def identificar(texto: str) -> str | None:
    if "nubank" in texto.lower() or "Movimentações" in texto and "Total de entradas" in texto:
        return "nubank"
    if "DETALHE DOS MOVIMENTOS" in texto and "ID da operação" in texto:
        return "mercadopago"
    return None


def ler_nubank(texto: str) -> list[Transacao]:
    transacoes = []
    data_atual = None
    sinal = 1
    contagem: dict[tuple, int] = {}
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        m = DATA_NU.match(linha)
        if m:
            data_atual = date(int(m.group(3)), MESES_ABREV[m.group(2)], int(m.group(1)))
        if "Total de entradas" in linha and data_atual and m:
            sinal = 1
            continue
        if "Total de saídas" in linha:
            sinal = -1
            continue
        if "Total de entradas" in linha:
            sinal = 1
            continue
        if data_atual is None or linha.startswith(" " * 40):
            continue
        valor = VALOR_FIM.search(linha)
        corpo = linha[:valor.start()] if valor else ""
        corpo = DATA_NU.sub("", corpo).strip()
        if not valor or not corpo or "Saldo" in corpo:
            continue
        partes = re.split(r"\s{2,}", corpo)
        tipo = partes[0]
        detalhe = " ".join(partes[1:])
        detalhe = re.split(r" - [•\d]", detalhe)[0].strip(" -")
        quantia = sinal * centavos(valor.group(1).replace("-", ""))
        chave = (data_atual, tipo, detalhe, quantia)
        contagem[chave] = contagem.get(chave, 0) + 1
        bruto = f"nu|{data_atual}|{tipo}|{detalhe}|{quantia}|{contagem[chave]}"
        transacoes.append(
            Transacao("nubank", data_atual, tipo, quantia, hashlib.sha1(bruto.encode()).hexdigest()[:20], detalhe)
        )
    return transacoes


def ler_mercadopago(texto: str) -> list[Transacao]:
    corpo = texto.split("DETALHE DOS MOVIMENTOS", 1)[-1]
    linhas = corpo.splitlines()
    ancoras: list[dict] = []
    pendentes: list[str] = []
    ultima: dict | None = None
    anterior_vazia = True
    for linha in linhas:
        if not linha.strip():
            anterior_vazia = True
            continue
        achado = LINHA_MP.search(linha)
        data = DATA_MP.match(linha.strip()) if achado else None
        if achado and data:
            texto_linha = linha[: achado.start()]
            texto_linha = DATA_MP.sub(" ", texto_linha).strip()
            ultima = {
                "data": date(int(data.group(3)), int(data.group(2)), int(data.group(1))),
                "id": achado.group(1),
                "valor": achado.group(2),
                "partes": pendentes + ([texto_linha] if texto_linha else []),
            }
            ancoras.append(ultima)
            pendentes = []
            anterior_vazia = False
            continue
        inicio = len(linha) - len(linha.lstrip())
        texto_linha = linha.strip()
        if inicio < 8 or inicio > 30 or len(texto_linha) > 45 or texto_linha.startswith("Data"):
            anterior_vazia = False
            continue
        if not anterior_vazia and ultima is not None and not pendentes:
            ultima["partes"].append(texto_linha)
        else:
            pendentes.append(texto_linha)
        anterior_vazia = False
    return [
        Transacao(
            "mercadopago",
            a["data"],
            " ".join(" ".join(a["partes"]).split()),
            centavos(a["valor"].replace("-", "")) * (-1 if "-" in a["valor"] else 1),
            f"mp|{a['id']}",
        )
        for a in ancoras
    ]


def ler_arquivo(caminho: Path) -> tuple[str | None, list[Transacao]]:
    texto = texto_pdf(caminho)
    banco = identificar(texto)
    if banco == "nubank":
        return banco, ler_nubank(texto)
    if banco == "mercadopago":
        return banco, ler_mercadopago(texto)
    return None, []
