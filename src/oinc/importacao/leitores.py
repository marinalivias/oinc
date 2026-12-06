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
    fatura: str = ""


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
    if "Período vigente" in texto and "TRANSAÇÕES" in texto:
        return "nubank_cartao"
    if "nubank" in texto.lower() or "Movimentações" in texto and "Total de entradas" in texto:
        return "nubank"
    if "DETALHE DOS MOVIMENTOS" in texto and "ID da operação" in texto:
        return "mercadopago"
    return None


RENDIMENTO_NU = re.compile(r"Rendimento líquido\s+\+([\d.]+,\d{2})")
PERIODO_NU = re.compile(r"(\d{2}) DE ([A-ZÇ]+) DE (\d{4}) a (\d{2}) DE ([A-ZÇ]+) DE (\d{4})")
MESES_EXTENSO = {
    "JANEIRO": 1, "FEVEREIRO": 2, "MARÇO": 3, "ABRIL": 4, "MAIO": 5, "JUNHO": 6,
    "JULHO": 7, "AGOSTO": 8, "SETEMBRO": 9, "OUTUBRO": 10, "NOVEMBRO": 11, "DEZEMBRO": 12,
}


def ler_nubank(texto: str) -> list[Transacao]:
    transacoes = []
    rendimento = RENDIMENTO_NU.search(texto)
    periodo = PERIODO_NU.search(texto)
    if rendimento and periodo and centavos(rendimento.group(1)) > 0:
        fim = date(int(periodo.group(6)), MESES_EXTENSO[periodo.group(5)], int(periodo.group(4)))
        transacoes.append(
            Transacao("nubank", fim, "Rendimentos", centavos(rendimento.group(1)), f"nubank|rendimento|{fim:%Y-%m}")
        )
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
    vistos: dict[str, int] = {}
    transacoes = []
    for a in ancoras:
        vistos[a["id"]] = vistos.get(a["id"], 0) + 1
        sufixo = "" if vistos[a["id"]] == 1 else f"|{vistos[a['id']]}"
        transacoes.append(
            Transacao(
                "mercadopago",
                a["data"],
                " ".join(" ".join(a["partes"]).split()),
                centavos(a["valor"].replace("-", "")) * (-1 if "-" in a["valor"] else 1),
                f"mp|{a['id']}{sufixo}",
            )
        )
    return transacoes


FATURA_VENC = re.compile(r"Data de vencimento:\s*(\d{2}) ([A-Z]{3}) (\d{4})")
FATURA_PERIODO = re.compile(r"Período vigente:\s*(\d{2}) ([A-Z]{3}) a (\d{2}) ([A-Z]{3})")
FATURA_LIMITE = re.compile(r"Limite total do cartão de crédito:\s*R\$\s*([\d.]+,\d{2})")
FATURA_LINHA = re.compile(r"^\s+(\d{2}) ([A-Z]{3})\s{2,}(.*?)\s{2,}([−-]?R\$\s*[\d.]+,\d{2})\s*$")
FATURA_PARCELA = re.compile(r"\s*-\s*Parcela (\d+)/(\d+)$")


def _somar_meses(ano: int, mes: int, quantidade: int) -> tuple[int, int]:
    total = ano * 12 + (mes - 1) + quantidade
    return total // 12, total % 12 + 1


@dataclass
class InfoFatura:
    vencimento: date
    dia_fechamento: int
    dia_vencimento: int
    limite: int | None


def info_fatura(texto: str) -> InfoFatura | None:
    venc = FATURA_VENC.search(texto)
    periodo = FATURA_PERIODO.search(texto)
    if not venc or not periodo:
        return None
    limite = FATURA_LIMITE.search(texto)
    vencimento = date(int(venc.group(3)), MESES_ABREV[venc.group(2)], int(venc.group(1)))
    return InfoFatura(vencimento, int(periodo.group(3)), vencimento.day, centavos(limite.group(1)) if limite else None)


def ler_fatura_nubank(texto: str) -> list[Transacao]:
    info = info_fatura(texto)
    if info is None:
        return []
    corpo = texto.split("TRANSAÇÕES", 1)[-1]
    transacoes = []
    for linha in corpo.splitlines():
        m = FATURA_LINHA.match(linha)
        if not m:
            continue
        dia, mes_txt, descricao, valor_txt = m.groups()
        descricao = re.sub(r"^••••\s*\d{4}\s+", "", descricao.strip())
        if descricao.startswith("Pagamento em"):
            continue
        mes = MESES_ABREV[mes_txt]
        ano = info.vencimento.year - (1 if mes > info.vencimento.month else 0)
        negativo = valor_txt.startswith(("−", "-"))
        valor = centavos(valor_txt.lstrip("−-").replace("R$", "").strip())
        parcela = FATURA_PARCELA.search(descricao)
        numero = total = None
        if parcela:
            numero, total = int(parcela.group(1)), int(parcela.group(2))
            descricao = descricao[: parcela.start()].strip()
        quando = date(ano, mes, int(dia))
        base = None
        if total:
            a1, m1 = _somar_meses(info.vencimento.year, info.vencimento.month, -(numero - 1))
            base = f"nucc|{descricao.lower()}|{total}|{a1}-{m1:02d}"
        origem = f"{base}|{numero}" if base else hashlib.sha1(f"nucc|{quando}|{descricao}|{valor}|{negativo}".encode()).hexdigest()[:20]
        transacoes.append(
            Transacao(
                "nubank_cartao",
                quando,
                descricao,
                valor if negativo else -valor,
                origem,
                f"{numero}/{total}" if total else "",
                f"{info.vencimento.year}-{info.vencimento.month:02d}",
            )
        )
    return transacoes


def ler_nubank_csv(texto: str) -> list[Transacao]:
    import csv
    import io

    transacoes = []
    for linha in csv.DictReader(io.StringIO(texto)):
        dia, mes, ano = map(int, linha["Data"].split("/"))
        partes = [p.strip() for p in linha["Descrição"].split(" - ")]
        tipo = partes[0]
        detalhe = partes[1] if len(partes) > 1 and not re.match(r"^[•\d]", partes[1]) else ""
        valor = round(float(linha["Valor"]) * 100)
        transacoes.append(Transacao("nubank", date(ano, mes, dia), tipo, valor, f"nucsv|{linha['Identificador']}", detalhe))
    return transacoes


def ler_arquivo(caminho: Path) -> tuple[str | None, list[Transacao]]:
    if caminho.suffix.lower() == ".csv":
        texto = caminho.read_text(encoding="utf-8-sig")
        if texto.startswith("Data,Valor,Identificador,Descrição"):
            return "nubank", ler_nubank_csv(texto)
        return None, []
    texto = texto_pdf(caminho)
    banco = identificar(texto)
    if banco == "nubank_cartao":
        return banco, ler_fatura_nubank(texto)
    if banco == "nubank":
        return banco, ler_nubank(texto)
    if banco == "mercadopago":
        return banco, ler_mercadopago(texto)
    return None, []
