import sqlite3
from dataclasses import dataclass

from financas.util import intervalo_mes


@dataclass
class ResumoMes:
    receitas: int
    despesas: int

    @property
    def resultado(self) -> int:
        return self.receitas - self.despesas


@dataclass
class GastoCategoria:
    categoria_id: str
    nome: str
    cor: str
    total: int


def saldos_por_conta(con: sqlite3.Connection, ate: str | None = None) -> dict[str, int]:
    filtro_data = "AND m.data < ?" if ate else ""
    parametros = [ate] * 3 if ate else []
    sql = f"""
        SELECT c.id,
               c.saldo_inicial
               + COALESCE((SELECT SUM(m.valor) FROM movimentacao m
                           WHERE m.excluido = 0 AND m.tipo = 'receita' AND m.conta_id = c.id {filtro_data}), 0)
               - COALESCE((SELECT SUM(m.valor) FROM movimentacao m
                           WHERE m.excluido = 0 AND m.tipo IN ('despesa', 'transferencia') AND m.conta_id = c.id {filtro_data}), 0)
               + COALESCE((SELECT SUM(m.valor) FROM movimentacao m
                           WHERE m.excluido = 0 AND m.tipo = 'transferencia' AND m.conta_destino_id = c.id {filtro_data}), 0)
               AS saldo
        FROM conta c
        WHERE c.excluido = 0
    """
    return {l["id"]: l["saldo"] for l in con.execute(sql, parametros).fetchall()}


def saldo_total(con: sqlite3.Connection, ate: str | None = None) -> int:
    return sum(saldos_por_conta(con, ate).values())


def resumo_mes(con: sqlite3.Connection, ano: int, mes: int) -> ResumoMes:
    inicio, fim = intervalo_mes(ano, mes)
    linha = con.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN tipo = 'receita' THEN valor END), 0) AS receitas,
               COALESCE(SUM(CASE WHEN tipo = 'despesa' THEN valor END), 0) AS despesas
        FROM movimentacao
        WHERE excluido = 0 AND data >= ? AND data < ?
        """,
        (inicio, fim),
    ).fetchone()
    return ResumoMes(linha["receitas"], linha["despesas"])


def gastos_por_categoria(con: sqlite3.Connection, ano: int, mes: int) -> list[GastoCategoria]:
    inicio, fim = intervalo_mes(ano, mes)
    linhas = con.execute(
        """
        SELECT COALESCE(pai.id, cat.id) AS id,
               COALESCE(pai.nome, cat.nome) AS nome,
               COALESCE(pai.cor, cat.cor) AS cor,
               SUM(m.valor) AS total
        FROM movimentacao m
        JOIN categoria cat ON cat.id = m.categoria_id
        LEFT JOIN categoria pai ON pai.id = cat.pai_id
        WHERE m.excluido = 0 AND m.tipo = 'despesa' AND m.data >= ? AND m.data < ?
        GROUP BY 1, 2, 3
        ORDER BY total DESC
        """,
        (inicio, fim),
    ).fetchall()
    return [GastoCategoria(l["id"], l["nome"], l["cor"], l["total"]) for l in linhas]
