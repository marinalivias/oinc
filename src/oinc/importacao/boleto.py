import re
from dataclasses import dataclass
from datetime import date, timedelta

BASE_ANTIGA = date(1997, 10, 7)
BASE_NOVA = date(2025, 2, 22)

LINHA_BANCO = re.compile(r"(\d{5})[.\s]?(\d{5})\s+(\d{5})[.\s]?(\d{6})\s+(\d{5})[.\s]?(\d{6})\s+(\d)\s+(\d{14})")
LINHA_CONVENIO = re.compile(r"(\d{11})[-\s]?(\d)\s+(\d{11})[-\s]?(\d)\s+(\d{11})[-\s]?(\d)\s+(\d{11})[-\s]?(\d)")
DATA = re.compile(r"(\d{2})/(\d{2})/(\d{4})")
VALOR = re.compile(r"(?:\(=\)\s*)?Valor (?:do documento|cobrado|a pagar|total)\D{0,40}?([\d.]+,\d{2})", re.IGNORECASE)
NOMES = re.compile(r"^\s*(?:Benefici[aá]rio|Cedente)(?:\s+final)?\s*:?\s*(.*)$", re.IGNORECASE | re.MULTILINE)


@dataclass
class Boleto:
    linha: str
    valor: int | None
    vencimento: date | None
    beneficiario: str


def vencimento_por_fator(fator: int, hoje: date | None = None) -> date | None:
    if fator == 0:
        return None
    hoje = hoje or date.today()
    candidatos = [BASE_ANTIGA + timedelta(days=fator)]
    if fator >= 1000:
        candidatos.append(BASE_NOVA + timedelta(days=fator - 1000))
    return min(candidatos, key=lambda d: abs((d - hoje).days))


def _centavos(texto: str) -> int:
    return int(texto.replace(".", "").replace(",", ""))


def _vencimento_no_texto(texto: str) -> date | None:
    for linha in texto.splitlines():
        if "vencimento" in linha.lower():
            achado = DATA.search(linha)
            if achado:
                dia, mes, ano = map(int, achado.groups())
                try:
                    return date(ano, mes, dia)
                except ValueError:
                    return None
    return None


def _beneficiario(texto: str) -> str:
    for achado in NOMES.finditer(texto):
        nome = re.split(r"\s{2,}|CNPJ|CPF|Ag[eê]ncia", achado.group(1).strip())[0].strip(" :-")
        if len(nome) >= 3 and not nome[0].isdigit():
            return nome
    return ""


def ler_boleto(texto: str, hoje: date | None = None) -> Boleto | None:
    valor = vencimento = None
    banco = LINHA_BANCO.search(texto)
    convenio = LINHA_CONVENIO.search(texto)
    if banco:
        linha = " ".join(banco.groups())
        campo = banco.group(8)
        vencimento = vencimento_por_fator(int(campo[:4]), hoje)
        valor = int(campo[4:]) or None
    elif convenio:
        partes = convenio.groups()
        linha = " ".join(partes)
        codigo = partes[0] + partes[2] + partes[4] + partes[6]
        if codigo[0] != "8":
            return None
        if codigo[2] in "68":
            valor = int(codigo[4:15]) or None
    else:
        return None
    if valor is None:
        achado = VALOR.search(texto)
        valor = _centavos(achado.group(1)) if achado else None
    vencimento = vencimento or _vencimento_no_texto(texto)
    return Boleto(linha=linha, valor=valor, vencimento=vencimento, beneficiario=_beneficiario(texto))
