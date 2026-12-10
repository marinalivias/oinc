import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from oinc import preferencias
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.servicos.cartao import fatura
from oinc.servicos.planos import orcamento_mes
from oinc.servicos.previsao import projetar
from oinc.util import formatar, somar_meses

HORA_LEMBRETE = time(9, 0)


@dataclass
class Aviso:
    chave: str
    titulo: str
    texto: str
    destino: str
    urgente: bool = False
    aba: str | None = None
    fatura: tuple[str, int, int] | None = None


@dataclass
class Lembrete:
    chave: str
    quando: datetime
    titulo: str
    texto: str


def _quando(dias: int) -> str:
    if dias == 0:
        return "vence hoje"
    if dias == 1:
        return "vence amanhã"
    return f"vence em {dias} dias"


def _atraso(dias: int) -> str:
    return "venceu ontem" if dias == 1 else f"venceu há {dias} dias"


def _faturas_abertas(con: sqlite3.Connection, hoje: date, meses: tuple[int, ...]):
    for cartao in RepositorioContas(con).cartoes():
        for passo in meses:
            ano, mes = somar_meses(hoje.year, hoje.month, passo)
            f = fatura(con, cartao, ano, mes)
            falta = f.total - f.pago
            if falta > 0:
                yield cartao, ano, mes, f, falta


def avisos(con: sqlite3.Connection, hoje: date | None = None) -> list[Aviso]:
    hoje = hoje or date.today()
    mes_atual = f"{hoje.year}-{hoje.month:02d}"
    lista: list[Aviso] = []

    repo = RepositorioContasFixas(con)
    for fixa, pago in repo.situacao_mes(hoje.year, hoje.month):
        if pago or fixa.dia_flexivel:
            continue
        valor = formatar(repo.valor_estimado(fixa, hoje.year, hoje.month))
        dias = fixa.dia - hoje.day
        chave = f"fixa:{fixa.id}:{mes_atual}"
        if dias < 0:
            lista.append(Aviso(chave, f"{fixa.descricao} atrasada", f"{valor}, {_atraso(-dias)}", "Planejamento", True, "fixas"))
        elif dias <= 3:
            lista.append(Aviso(chave, fixa.descricao, f"{valor}, {_quando(dias)}", "Planejamento", dias == 0, "fixas"))

    for cartao, ano, mes, f, falta in _faturas_abertas(con, hoje, (-1, 0, 1)):
        if hoje < f.fechamento:
            continue
        dias = (f.vencimento - hoje).days
        chave = f"fatura:{cartao.id}:{ano}-{mes:02d}"
        if dias < 0:
            lista.append(Aviso(chave, f"Fatura {cartao.nome} atrasada", f"{formatar(falta)}, {_atraso(-dias)}", "Cartões", True, fatura=(cartao.id, ano, mes)))
        elif dias <= 5:
            lista.append(Aviso(chave, f"Fatura {cartao.nome}", f"{formatar(falta)}, {_quando(dias)}", "Cartões", dias == 0, fatura=(cartao.id, ano, mes)))

    for item in orcamento_mes(con, hoje.year, hoje.month):
        if not item.limite:
            continue
        if item.parte > 1:
            lista.append(
                Aviso(f"limite:{item.categoria_id}:{mes_atual}:passou", f"{item.nome} passou do limite", f"{formatar(item.gasto)} de {formatar(item.limite)}", "Planejamento", aba="orcamento")
            )
        elif item.parte >= 0.9:
            lista.append(
                Aviso(f"limite:{item.categoria_id}:{mes_atual}:quase", f"{item.nome} quase no limite", f"Sobram {formatar(item.limite - item.gasto)}", "Planejamento", aba="orcamento")
            )

    previstos = projetar(con, 1, hoje=hoje)
    if previstos and previstos[0].saldo < 0:
        lista.append(
            Aviso(f"saldo:{mes_atual}", "Saldo pode ficar negativo", f"Previsão para o fim do mês: {formatar(previstos[0].saldo)}", "Planejamento", aba="previsao")
        )

    return sorted(lista, key=lambda a: not a.urgente)


def lembretes(con: sqlite3.Connection, agora: datetime | None = None, dias: int = 40) -> list[Lembrete]:
    agora = agora or datetime.now()
    hoje = agora.date()
    limite = hoje + timedelta(days=dias)
    vencimentos: list[tuple[str, date, str, str]] = []

    repo = RepositorioContasFixas(con)
    for passo in (0, 1):
        ano, mes = somar_meses(hoje.year, hoje.month, passo)
        for fixa, pago in repo.situacao_mes(ano, mes):
            if pago or fixa.dia_flexivel:
                continue
            try:
                dia = date(ano, mes, fixa.dia)
            except ValueError:
                continue
            valor = formatar(repo.valor_estimado(fixa, ano, mes))
            vencimentos.append((f"fixa:{fixa.id}:{ano}-{mes:02d}", dia, fixa.descricao, valor))

    for cartao, ano, mes, f, falta in _faturas_abertas(con, hoje, (0, 1)):
        vencimentos.append((f"fatura:{cartao.id}:{ano}-{mes:02d}", f.vencimento, f"Fatura {cartao.nome}", formatar(falta)))

    lista = []
    for chave, dia, titulo, valor in vencimentos:
        if not hoje <= dia <= limite:
            continue
        for antes, texto in ((1, "vence amanhã"), (0, "vence hoje")):
            quando = datetime.combine(dia - timedelta(days=antes), HORA_LEMBRETE)
            if quando > agora:
                lista.append(Lembrete(f"{chave}:{antes}", quando, titulo, f"{valor}, {texto}"))
    return sorted(lista, key=lambda l: l.quando)


def lidos() -> set[str]:
    return set(preferencias.ler().get("avisos_lidos") or [])


def marcar_lido(chave: str, lido: bool = True, atuais: list[Aviso] | None = None) -> None:
    marcados = lidos()
    if lido:
        marcados.add(chave)
    else:
        marcados.discard(chave)
    if atuais is not None:
        marcados &= {a.chave for a in atuais}
    preferencias.salvar("avisos_lidos", sorted(marcados))
