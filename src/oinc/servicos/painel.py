import calendar
import sqlite3
from dataclasses import dataclass
from datetime import date

from oinc.servicos.saldo import gastos_por_categoria, resumo_mes
from oinc.util import MESES, formatar, somar_meses


@dataclass
class Humor:
    mascote: str
    titulo: str
    texto: str


@dataclass
class Dica:
    tipo: str
    texto: str


def tem_lancamentos(con: sqlite3.Connection, ano: int, mes: int) -> bool:
    inicio = f"{ano:04d}-{mes:02d}-01"
    fim_ano, fim_mes = somar_meses(ano, mes, 1)
    fim = f"{fim_ano:04d}-{fim_mes:02d}-01"
    return con.execute(
        "SELECT 1 FROM movimentacao WHERE excluido = 0 AND data >= ? AND data < ? LIMIT 1", (inicio, fim)
    ).fetchone() is not None


def humor(con: sqlite3.Connection, ano: int, mes: int) -> Humor:
    nome = MESES[mes - 1].lower()
    if not tem_lancamentos(con, ano, mes):
        return Humor("mascote_dormindo.svg", "Tudo calminho", f"Nenhum lançamento em {nome} ainda.")
    resumo = resumo_mes(con, ano, mes)
    if resumo.resultado >= 0 and resumo.receitas > 0:
        return Humor("mascote_feliz.svg", "Mandou bem!", f"Sobraram {formatar(resumo.resultado)} em {nome}.")
    if resumo.resultado < 0:
        return Humor(
            "mascote_preocupado.svg",
            "Opa, cuidado!",
            f"Saíram {formatar(-resumo.resultado)} a mais do que entrou em {nome}.",
        )
    return Humor("mascote.svg", "Tudo certo", "Nada saiu nem entrou por enquanto.")


def pode_gastar_por_dia(con: sqlite3.Connection, ano: int, mes: int, hoje: date | None = None) -> int | None:
    hoje = hoje or date.today()
    if (ano, mes) != (hoje.year, hoje.month):
        return None
    resumo = resumo_mes(con, ano, mes)
    dias_restantes = calendar.monthrange(ano, mes)[1] - hoje.day + 1
    return max(resumo.resultado, 0) // dias_restantes


def dicas(con: sqlite3.Connection, ano: int, mes: int, limite: int = 2) -> list[Dica]:
    resultado: list[Dica] = []
    atual = {g.nome: g.total for g in gastos_por_categoria(con, ano, mes)}
    ano_ant, mes_ant = somar_meses(ano, mes, -1)
    anterior = {g.nome: g.total for g in gastos_por_categoria(con, ano_ant, mes_ant)}
    nome_ant = MESES[mes_ant - 1].lower()

    variacoes = [
        (nome, (atual.get(nome, 0) - total) / total, atual.get(nome, 0) - total)
        for nome, total in anterior.items()
        if total > 0
    ]
    subidas = [v for v in variacoes if v[1] >= 0.2 and v[2] >= 2000]
    if subidas:
        nome, taxa, _ = max(subidas, key=lambda v: v[2])
        resultado.append(Dica("alerta", f"{nome} subiu {taxa * 100:.0f}% em relação a {nome_ant}"))
    quedas = [v for v in variacoes if v[1] <= -0.2 and v[2] <= -2000]
    if quedas:
        nome, taxa, _ = min(quedas, key=lambda v: v[2])
        if atual.get(nome, 0) == 0:
            texto = f"Nada gasto com {nome} até agora, contra {formatar(anterior[nome])} em {nome_ant}"
        else:
            texto = f"Você gastou {-taxa * 100:.0f}% menos com {nome} que em {nome_ant}"
        resultado.append(Dica("conquista", texto))

    resumo = resumo_mes(con, ano, mes)
    if resumo.resultado > 0:
        outros = [
            resumo_mes(con, ano, m).resultado
            for m in range(1, mes)
            if tem_lancamentos(con, ano, m)
        ]
        if outros and resumo.resultado > max(outros):
            resultado.append(Dica("conquista", "Melhor mês do ano até agora"))

    if atual and len(resultado) < limite:
        nome = max(atual, key=atual.get)
        resultado.append(Dica("info", f"Seu maior gasto foi com {nome}: {formatar(atual[nome])}"))
    return resultado[:limite]
