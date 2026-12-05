import re
from dataclasses import dataclass
from datetime import date, timedelta

from oinc.util import para_centavos

METODOS_TEXTO = {
    "pix": "pix",
    "debito": "debito",
    "débito": "debito",
    "credito": "credito",
    "crédito": "credito",
    "cartao": "credito",
    "cartão": "credito",
    "dinheiro": "dinheiro",
    "boleto": "boleto",
}
RECEITA = {"recebi", "ganhei", "entrou", "entrada"}
LIGACOES = {"no", "na", "em", "de", "do", "da", "com", "pra", "para", "pro", "reais", "r$"}
VALOR = re.compile(r"^[+-]?(r\$)?\d[\d.,]*$", re.IGNORECASE)
PARCELAS = re.compile(r"^(\d{1,2})x$", re.IGNORECASE)
DATA = re.compile(r"^(\d{1,2})/(\d{1,2})(?:/(\d{2}|\d{4}))?$")
DIA = re.compile(r"^dia$", re.IGNORECASE)


@dataclass
class Rascunho:
    valor: int
    descricao: str
    tipo: str | None = None
    metodo: str | None = None
    parcelas: int = 1
    data: date | None = None


def _data(dia: int, mes: int, ano: int | None, hoje: date) -> date:
    if ano is None:
        ano = hoje.year
        if (mes, dia) > (hoje.month, hoje.day):
            ano -= 1
    elif ano < 100:
        ano += 2000
    return date(ano, mes, dia)


def interpretar(texto: str, hoje: date | None = None) -> Rascunho:
    hoje = hoje or date.today()
    palavras = texto.strip().split()
    quando = None
    pular = False
    valor = None
    tipo = None
    metodo = None
    parcelas = 1
    resto = []
    for posicao, palavra in enumerate(palavras):
        minuscula = palavra.lower()
        if pular:
            pular = False
            continue
        if minuscula == "ontem":
            quando = hoje - timedelta(days=1)
        elif minuscula == "anteontem":
            quando = hoje - timedelta(days=2)
        elif minuscula == "hoje":
            quando = hoje
        elif DATA.match(minuscula):
            d, m, a = DATA.match(minuscula).groups()
            try:
                quando = _data(int(d), int(m), int(a) if a else None, hoje)
            except ValueError:
                raise ValueError("Data inválida")
        elif DIA.match(minuscula) and posicao + 1 < len(palavras) and palavras[posicao + 1].isdigit():
            dia = int(palavras[posicao + 1])
            pular = True
            try:
                quando = hoje.replace(day=dia) if dia <= hoje.day else _data(dia, hoje.month - 1 or 12, hoje.year - (hoje.month == 1), hoje)
            except ValueError:
                raise ValueError("Dia inválido")
        elif valor is None and VALOR.match(minuscula):
            if minuscula.startswith("+"):
                tipo = "receita"
            valor = abs(para_centavos(minuscula.lstrip("+")))
        elif PARCELAS.match(minuscula):
            parcelas = int(PARCELAS.match(minuscula).group(1))
            metodo = metodo or "credito"
        elif minuscula in METODOS_TEXTO:
            metodo = METODOS_TEXTO[minuscula]
        elif minuscula in RECEITA:
            tipo = "receita"
        else:
            resto.append(palavra)
    if not valor:
        raise ValueError("Digite um valor, por exemplo: 4 vendinha")
    while resto and resto[0].lower() in LIGACOES:
        resto.pop(0)
    while resto and resto[-1].lower() in LIGACOES:
        resto.pop()
    descricao = " ".join(resto)
    descricao = descricao[:1].upper() + descricao[1:]
    return Rascunho(valor, descricao, tipo, metodo, max(parcelas, 1), quando)
