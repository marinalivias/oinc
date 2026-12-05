import re
from dataclasses import dataclass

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


@dataclass
class Rascunho:
    valor: int
    descricao: str
    tipo: str | None = None
    metodo: str | None = None
    parcelas: int = 1


def interpretar(texto: str) -> Rascunho:
    palavras = texto.strip().split()
    valor = None
    tipo = None
    metodo = None
    parcelas = 1
    resto = []
    for palavra in palavras:
        minuscula = palavra.lower()
        if valor is None and VALOR.match(minuscula):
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
    return Rascunho(valor, descricao, tipo, metodo, max(parcelas, 1))
