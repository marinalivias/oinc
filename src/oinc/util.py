import re
import uuid
from datetime import date, datetime, timezone

MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]


def novo_id() -> str:
    return str(uuid.uuid4())


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def para_centavos(texto: str) -> int:
    limpo = re.sub(r"[^\d,.\-]", "", str(texto).strip())
    if not limpo or not re.search(r"\d", limpo):
        raise ValueError("Valor inválido")
    negativo = limpo.startswith("-")
    limpo = limpo.lstrip("-")
    if "," in limpo:
        inteiro, _, decimal = limpo.rpartition(",")
        inteiro = inteiro.replace(".", "")
    elif limpo.count(".") == 1 and len(limpo.split(".")[1]) <= 2:
        inteiro, _, decimal = limpo.partition(".")
    else:
        inteiro, decimal = limpo.replace(".", ""), ""
    if not inteiro.isdigit() and inteiro != "":
        raise ValueError("Valor inválido")
    if not decimal.isdigit() and decimal != "":
        raise ValueError("Valor inválido")
    if len(decimal) > 2:
        raise ValueError("Valor inválido")
    centavos = int(inteiro or 0) * 100 + int(decimal.ljust(2, "0") or 0)
    return -centavos if negativo else centavos


def formatar(centavos: int, sinal: bool = False) -> str:
    absoluto = abs(centavos)
    reais = f"{absoluto // 100:,}".replace(",", ".")
    texto = f"R$ {reais},{absoluto % 100:02d}"
    if centavos < 0:
        return f"-{texto}"
    if sinal and centavos > 0:
        return f"+{texto}"
    return texto


def para_data(texto: str) -> date:
    texto = texto.strip()
    for formato in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue
    raise ValueError("Data inválida")


def formatar_data(valor: date | str) -> str:
    if isinstance(valor, str):
        valor = date.fromisoformat(valor)
    return valor.strftime("%d/%m/%Y")


def intervalo_mes(ano: int, mes: int) -> tuple[str, str]:
    inicio = date(ano, mes, 1)
    fim = date(ano + 1, 1, 1) if mes == 12 else date(ano, mes + 1, 1)
    return inicio.isoformat(), fim.isoformat()


def somar_meses(ano: int, mes: int, quantidade: int) -> tuple[int, int]:
    total = ano * 12 + (mes - 1) + quantidade
    return total // 12, total % 12 + 1


def nome_mes(ano: int, mes: int) -> str:
    return f"{MESES[mes - 1]} de {ano}"


def curto(centavos: int) -> str:
    reais = centavos / 100
    sinal = "-" if reais < 0 else ""
    reais = abs(reais)
    if reais >= 1000:
        texto = f"{reais / 1000:.1f}".rstrip("0").rstrip(".").replace(".", ",")
        return f"{sinal}R$ {texto} mil"
    return f"{sinal}R$ {reais:.0f}"
