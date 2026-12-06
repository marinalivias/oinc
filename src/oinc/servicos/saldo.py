import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

from oinc.util import intervalo_mes


def amanha() -> str:
    return (date.today() + timedelta(days=1)).isoformat()


@dataclass
class ResumoMes:
    receitas: int
    despesas: int
    guardado: int = 0

    @property
    def resultado(self) -> int:
        return self.receitas - self.despesas

    @property
    def livre(self) -> int:
        return self.resultado - self.guardado


@dataclass
class GastoCategoria:
    categoria_id: str
    nome: str
    cor: str
    icone: str
    total: int


def saldos_por_conta(con: sqlite3.Connection, ate: str | None = None) -> dict[str, int]:
    filtro_data = "AND m.data < ?" if ate else ""
    parametros = [ate] * 4 if ate else []
    sql = f"""
        SELECT c.id,
               c.saldo_inicial
               + COALESCE((SELECT SUM(m.valor) FROM movimentacao m
                           WHERE m.excluido = 0 AND m.tipo = 'receita' AND m.conta_id = c.id {filtro_data}), 0)
               - COALESCE((SELECT SUM(m.valor) FROM movimentacao m
                           WHERE m.excluido = 0 AND m.tipo IN ('despesa', 'transferencia') AND m.conta_id = c.id {filtro_data}), 0)
               + COALESCE((SELECT SUM(m.valor) FROM movimentacao m
                           WHERE m.excluido = 0 AND m.tipo = 'transferencia' AND m.conta_destino_id = c.id {filtro_data}), 0)
               - COALESCE((SELECT SUM(m.valor) FROM cofrinho_movimento m
                           WHERE m.excluido = 0 AND m.afeta_conta = 1 AND m.conta_id = c.id {filtro_data}), 0)
               AS saldo
        FROM conta c
        WHERE c.excluido = 0
    """
    return {l["id"]: l["saldo"] for l in con.execute(sql, parametros).fetchall()}


def contas_cartao(con: sqlite3.Connection) -> set[str]:
    return {l[0] for l in con.execute("SELECT id FROM conta WHERE tipo = 'cartao'").fetchall()}


def cofrinhos_no_saldo(con: sqlite3.Connection, ate: str | None = None) -> dict[str, tuple[str, int]]:
    filtro = "AND m.data < ?" if ate else ""
    linhas = con.execute(
        f"""
        SELECT c.id, c.nome, COALESCE(SUM(m.valor), 0) AS total FROM cofrinho c
        LEFT JOIN cofrinho_movimento m ON m.cofrinho_id = c.id AND m.excluido = 0 {filtro}
        WHERE c.excluido = 0 AND c.contar_no_saldo = 1
        GROUP BY c.id, c.nome
        """,
        [ate] if ate else [],
    ).fetchall()
    return {l["id"]: (l["nome"], l["total"]) for l in linhas}


def saldo_total(con: sqlite3.Connection, ate: str | None = None) -> int:
    cartoes = contas_cartao(con)
    contas = sum(v for k, v in saldos_por_conta(con, ate).items() if k not in cartoes)
    return contas + sum(v for _, v in cofrinhos_no_saldo(con, ate).values())


def resumo_mes(con: sqlite3.Connection, ano: int, mes: int) -> ResumoMes:
    return resumo_periodo(con, *intervalo_mes(ano, mes))


def resumo_periodo(con: sqlite3.Connection, inicio: str, fim: str) -> ResumoMes:
    linha = con.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN tipo = 'receita' THEN valor END), 0) AS receitas,
               COALESCE(SUM(CASE WHEN tipo = 'despesa' THEN valor END), 0) AS despesas
        FROM movimentacao
        WHERE excluido = 0 AND data >= ? AND data < ?
        """,
        (inicio, fim),
    ).fetchone()
    guardado = con.execute(
        "SELECT COALESCE(SUM(valor), 0) FROM cofrinho_movimento WHERE excluido = 0 AND afeta_conta = 1 AND data >= ? AND data < ?",
        (inicio, fim),
    ).fetchone()[0]
    return ResumoMes(linha["receitas"], linha["despesas"], guardado)


def gastos_por_categoria(con: sqlite3.Connection, ano: int, mes: int) -> list[GastoCategoria]:
    return gastos_por_categoria_periodo(con, *intervalo_mes(ano, mes))


def gastos_por_categoria_periodo(con: sqlite3.Connection, inicio: str, fim: str) -> list[GastoCategoria]:
    linhas = con.execute(
        """
        SELECT COALESCE(pai.id, cat.id) AS id,
               COALESCE(pai.nome, cat.nome) AS nome,
               COALESCE(pai.cor, cat.cor) AS cor,
               COALESCE(pai.icone, cat.icone) AS icone,
               SUM(m.valor) AS total
        FROM movimentacao m
        JOIN categoria cat ON cat.id = m.categoria_id
        LEFT JOIN categoria pai ON pai.id = cat.pai_id
        WHERE m.excluido = 0 AND m.tipo = 'despesa' AND m.data >= ? AND m.data < ?
        GROUP BY 1, 2, 3, 4
        ORDER BY total DESC
        """,
        (inicio, fim),
    ).fetchall()
    return [GastoCategoria(l["id"], l["nome"], l["cor"], l["icone"], l["total"]) for l in linhas]


def _por_dia(con: sqlite3.Connection, ano: int, mes: int, expressao: str, filtro: str) -> dict[int, int]:
    inicio, fim = intervalo_mes(ano, mes)
    linhas = con.execute(
        f"""
        SELECT CAST(substr(data, 9, 2) AS INTEGER) AS dia, SUM({expressao}) AS total
        FROM movimentacao
        WHERE excluido = 0 AND data >= ? AND data < ? {filtro}
        GROUP BY dia
        """,
        (inicio, fim),
    ).fetchall()
    return {l["dia"]: l["total"] for l in linhas}


def gastos_por_dia(con: sqlite3.Connection, ano: int, mes: int) -> dict[int, int]:
    return _por_dia(con, ano, mes, "valor", "AND tipo = 'despesa'")


def evolucao_saldo(con: sqlite3.Connection, ano: int, mes: int, ate_dia: int) -> list[tuple[int, int]]:
    inicio, _ = intervalo_mes(ano, mes)
    saldo = saldo_total(con, ate=inicio)
    cartoes = "(SELECT id FROM conta WHERE tipo = 'cartao')"
    variacao = _por_dia(
        con,
        ano,
        mes,
        f"""CASE
            WHEN conta_id IN {cartoes} AND tipo = 'transferencia' AND conta_destino_id NOT IN {cartoes} THEN valor
            WHEN conta_id IN {cartoes} THEN 0
            WHEN tipo = 'receita' THEN valor
            WHEN tipo = 'despesa' THEN -valor
            WHEN tipo = 'transferencia' AND conta_destino_id IN {cartoes} THEN -valor
            ELSE 0 END""",
        "",
    )
    cofrinho = {
        l["dia"]: l["total"]
        for l in con.execute(
            "SELECT CAST(substr(data, 9, 2) AS INTEGER) AS dia, SUM(valor) AS total FROM cofrinho_movimento "
            "WHERE excluido = 0 AND afeta_conta = 1 AND data >= ? AND data < ? "
            "AND cofrinho_id NOT IN (SELECT id FROM cofrinho WHERE contar_no_saldo = 1) GROUP BY dia",
            intervalo_mes(ano, mes),
        ).fetchall()
    }
    pontos = [(0, saldo)]
    for dia in range(1, ate_dia + 1):
        saldo += variacao.get(dia, 0) - cofrinho.get(dia, 0)
        pontos.append((dia, saldo))
    return pontos


def totais_categorias(con: sqlite3.Connection, inicio: str, fim: str) -> dict[str, tuple[int, int]]:
    linhas = con.execute(
        """
        SELECT categoria_id AS id, SUM(valor) AS total, COUNT(*) AS qtd FROM movimentacao
        WHERE excluido = 0 AND tipo <> 'transferencia' AND categoria_id IS NOT NULL AND data >= ? AND data < ?
        GROUP BY categoria_id
        """,
        (inicio, fim),
    ).fetchall()
    return {l["id"]: (l["total"], l["qtd"]) for l in linhas}


def gastos_por_mes(con: sqlite3.Connection, ano: int) -> dict[int, int]:
    linhas = con.execute(
        """
        SELECT CAST(substr(data, 6, 2) AS INTEGER) AS mes, SUM(valor) AS total FROM movimentacao
        WHERE excluido = 0 AND tipo = 'despesa' AND data >= ? AND data < ?
        GROUP BY mes
        """,
        (f"{ano}-01-01", f"{ano + 1}-01-01"),
    ).fetchall()
    return {l["mes"]: l["total"] for l in linhas}


def evolucao_ano(con: sqlite3.Connection, ano: int, ate_mes: int) -> list[tuple[int, int]]:
    pontos = [(0, saldo_total(con, ate=f"{ano}-01-01"))]
    for mes in range(1, ate_mes + 1):
        fim = f"{ano + 1}-01-01" if mes == 12 else f"{ano}-{mes + 1:02d}-01"
        hoje = date.today()
        if (ano, mes) == (hoje.year, hoje.month):
            fim = amanha()
        pontos.append((mes, saldo_total(con, ate=fim)))
    return pontos
