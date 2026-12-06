import calendar
import sqlite3
from dataclasses import dataclass
from datetime import date

from oinc.servicos.saldo import gastos_por_categoria, gastos_por_categoria_periodo, resumo_mes, resumo_periodo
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
    destaque: str | None = None
    cor: str | None = None


GENERICAS = {"Outros gastos", "Fatura do cartão"}


def _variacao_texto(nome: str, antes: int, depois: int, quando: str) -> tuple[str, str]:
    if antes == 0:
        return "alerta", f"{nome} apareceu agora: {formatar(depois)}, nada em {quando}"
    taxa = (depois - antes) / antes
    if depois == 0:
        return "conquista", f"Nada gasto com {nome} até agora, contra {formatar(antes)} em {quando}"
    if taxa >= 1:
        return "alerta", f"{nome} foi de {formatar(antes)} em {quando} para {formatar(depois)} agora"
    if taxa > 0:
        return "alerta", f"{nome} subiu {taxa * 100:.0f}% em relação a {quando}"
    return "conquista", f"Você gastou {-taxa * 100:.0f}% menos com {nome} que em {quando}"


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


def humor_ano(con: sqlite3.Connection, ano: int) -> Humor:
    resumo = resumo_periodo(con, f"{ano}-01-01", f"{ano + 1}-01-01")
    if not (resumo.receitas or resumo.despesas):
        return Humor("mascote_dormindo.svg", "Tudo calminho", f"Nenhum lançamento em {ano} ainda.")
    if resumo.resultado >= 0:
        return Humor("mascote_feliz.svg", "Mandou bem!", f"Sobraram {formatar(resumo.resultado)} em {ano}.")
    return Humor("mascote_preocupado.svg", "Opa, cuidado!", f"Saíram {formatar(-resumo.resultado)} a mais do que entrou em {ano}.")


def pode_gastar_por_dia(con: sqlite3.Connection, ano: int, mes: int, hoje: date | None = None) -> int | None:
    hoje = hoje or date.today()
    if (ano, mes) != (hoje.year, hoje.month):
        return None
    resumo = resumo_mes(con, ano, mes)
    dias_restantes = calendar.monthrange(ano, mes)[1] - hoje.day + 1
    return max(resumo.livre, 0) // dias_restantes


def _comparar(atual: dict, anterior: dict, cores: dict, quando: str) -> list[Dica]:
    resultado = []
    nomes = (set(atual) | set(anterior)) - GENERICAS
    variacoes = []
    for nome in nomes:
        antes, depois = anterior.get(nome, 0), atual.get(nome, 0)
        if abs(depois - antes) < 2000 or (antes and abs(depois - antes) / antes < 0.2):
            continue
        variacoes.append((nome, antes, depois))
    subidas = [v for v in variacoes if v[2] > v[1] and v[1] > 0]
    if subidas:
        nome, antes, depois = max(subidas, key=lambda v: v[2] - v[1])
        tipo, texto = _variacao_texto(nome, antes, depois, quando)
        resultado.append(Dica(tipo, texto, nome, cores.get(nome)))
    quedas = [v for v in variacoes if v[2] < v[1]]
    if quedas:
        nome, antes, depois = min(quedas, key=lambda v: v[2] - v[1])
        tipo, texto = _variacao_texto(nome, antes, depois, quando)
        resultado.append(Dica(tipo, texto, nome, cores.get(nome)))
    return resultado


def dicas(con: sqlite3.Connection, ano: int, mes: int, limite: int = 2) -> list[Dica]:
    gastos = gastos_por_categoria(con, ano, mes)
    atual = {g.nome: g.total for g in gastos}
    ano_ant, mes_ant = somar_meses(ano, mes, -1)
    anteriores = gastos_por_categoria(con, ano_ant, mes_ant)
    anterior = {g.nome: g.total for g in anteriores}
    cores = {g.nome: g.cor for g in gastos + anteriores}
    resultado = _comparar(atual, anterior, cores, MESES[mes_ant - 1].lower())

    resumo = resumo_mes(con, ano, mes)
    if resumo.resultado > 0:
        outros = [resumo_mes(con, ano, m).resultado for m in range(1, mes) if tem_lancamentos(con, ano, m)]
        if outros and resumo.resultado > max(outros):
            resultado.append(Dica("conquista", "Melhor mês do ano até agora"))

    especificos = {k: v for k, v in atual.items() if k not in GENERICAS}
    if especificos and len(resultado) < limite:
        nome = max(especificos, key=especificos.get)
        resultado.append(Dica("info", f"Seu maior gasto foi com {nome}: {formatar(especificos[nome])}", nome, cores.get(nome)))
    return resultado[:limite]


def dicas_ano(con: sqlite3.Connection, ano: int, limite: int = 3) -> list[Dica]:
    gastos = gastos_por_categoria_periodo(con, f"{ano}-01-01", f"{ano + 1}-01-01")
    anteriores = gastos_por_categoria_periodo(con, f"{ano - 1}-01-01", f"{ano}-01-01")
    cores = {g.nome: g.cor for g in gastos + anteriores}
    resultado = []
    if anteriores:
        resultado += _comparar({g.nome: g.total for g in gastos}, {g.nome: g.total for g in anteriores}, cores, str(ano - 1))
    meses = [(m, resumo_mes(con, ano, m)) for m in range(1, 13) if tem_lancamentos(con, ano, m)]
    if meses:
        melhor = max(meses, key=lambda x: x[1].resultado)
        pior = min(meses, key=lambda x: x[1].resultado)
        resultado.append(Dica("conquista", f"Melhor mês: {MESES[melhor[0] - 1].lower()}, sobraram {formatar(melhor[1].resultado)}"))
        if pior[1].resultado < 0:
            resultado.append(Dica("alerta", f"Mês mais apertado: {MESES[pior[0] - 1].lower()}, faltaram {formatar(-pior[1].resultado)}"))
    especificos = [g for g in gastos if g.nome not in GENERICAS]
    if especificos and len(resultado) < limite:
        g = especificos[0]
        resultado.append(Dica("info", f"Seu maior gasto do ano foi com {g.nome}: {formatar(g.total)}", g.nome, g.cor))
    return resultado[:limite]
