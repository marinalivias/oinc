import sqlite3
from dataclasses import dataclass
from datetime import date

from oinc.modelos import METODOS
from oinc.servicos.saldo import GastoCategoria, ResumoMes, gastos_por_categoria_periodo, resumo_mes
from oinc.util import intervalo_mes


@dataclass
class Medias:
    receitas: int
    despesas: int
    guardado: int
    meses: int


def meses_do_ano(con: sqlite3.Connection, ano: int) -> list[tuple[int, ResumoMes]]:
    return [(mes, resumo_mes(con, ano, mes)) for mes in range(1, 13)]


def medias(resumos: list[ResumoMes]) -> Medias:
    com_dados = [r for r in resumos if r.receitas or r.despesas or r.guardado]
    if not com_dados:
        return Medias(0, 0, 0, 0)
    n = len(com_dados)
    return Medias(
        sum(r.receitas for r in com_dados) // n,
        sum(r.despesas for r in com_dados) // n,
        sum(r.guardado for r in com_dados) // n,
        n,
    )


def categorias_ano(con: sqlite3.Connection, ano: int) -> list[GastoCategoria]:
    return gastos_por_categoria_periodo(con, f"{ano}-01-01", f"{ano + 1}-01-01")


def por_metodo(con: sqlite3.Connection, inicio: str, fim: str) -> list[tuple[str, int]]:
    linhas = con.execute(
        """
        SELECT COALESCE(metodo, 'outro') AS metodo, SUM(valor) AS total FROM movimentacao
        WHERE excluido = 0 AND tipo = 'despesa' AND data >= ? AND data < ?
        GROUP BY 1 ORDER BY total DESC
        """,
        (inicio, fim),
    ).fetchall()
    return [(METODOS.get(l["metodo"], "Sem método"), l["total"]) for l in linhas]


def por_metodo_mes(con: sqlite3.Connection, ano: int, mes: int) -> list[tuple[str, int]]:
    return por_metodo(con, *intervalo_mes(ano, mes))


def historico(con: sqlite3.Connection, ate: date | None = None) -> list[tuple[int, int, ResumoMes]]:
    limite = (ate or date.today()).strftime("%Y-%m")
    linhas = con.execute(
        """
        SELECT mes FROM (
            SELECT DISTINCT substr(data, 1, 7) AS mes FROM movimentacao WHERE excluido = 0
            UNION SELECT DISTINCT substr(data, 1, 7) FROM cofrinho_movimento WHERE excluido = 0
        ) WHERE mes <= ? ORDER BY 1 DESC
        """,
        (limite,),
    ).fetchall()
    resultado = []
    for linha in linhas:
        ano, mes = map(int, linha[0].split("-"))
        resultado.append((ano, mes, resumo_mes(con, ano, mes)))
    return resultado


def anos_com_dados(con: sqlite3.Connection) -> list[int]:
    return sorted({ano for ano, _, _ in historico(con)}, reverse=True)
