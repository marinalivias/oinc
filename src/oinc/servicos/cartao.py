import calendar
import sqlite3
from dataclasses import dataclass
from datetime import date, timedelta

from oinc.modelos import Conta, Movimentacao
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.util import MESES, somar_meses


def _dia(ano: int, mes: int, dia: int) -> date:
    return date(ano, mes, min(dia, calendar.monthrange(ano, mes)[1]))


@dataclass
class Fatura:
    cartao: Conta
    ano: int
    mes: int
    inicio: date
    fechamento: date
    vencimento: date
    compras: list[dict]
    pagamentos: list[dict]

    @property
    def nome(self) -> str:
        return f"Fatura de {MESES[self.mes - 1].lower()} de {self.ano}"

    @property
    def total(self) -> int:
        gastos = sum(c["valor"] for c in self.compras if c["tipo"] == "despesa")
        estornos = sum(c["valor"] for c in self.compras if c["tipo"] == "receita")
        return gastos - estornos

    @property
    def pago(self) -> int:
        return sum(p["valor"] for p in self.pagamentos)

    def situacao(self, hoje: date | None = None) -> str:
        hoje = hoje or date.today()
        if self.total <= 0 and hoje >= self.fechamento:
            return "Sem gastos"
        if self.pago >= self.total > 0:
            return "Paga"
        if hoje < self.fechamento:
            return "Aberta"
        if hoje <= self.vencimento:
            return "Fechada"
        return "Atrasada" if self.pago == 0 else "Paga em parte"


def datas_fatura(cartao: Conta, ano: int, mes: int) -> tuple[date, date, date]:
    vencimento = _dia(ano, mes, cartao.dia_vencimento)
    if cartao.dia_fechamento < cartao.dia_vencimento:
        fechamento = _dia(ano, mes, cartao.dia_fechamento)
    else:
        a, m = somar_meses(ano, mes, -1)
        fechamento = _dia(a, m, cartao.dia_fechamento)
    a, m = somar_meses(fechamento.year, fechamento.month, -1)
    inicio = _dia(a, m, cartao.dia_fechamento)
    return inicio, fechamento, vencimento


def fatura_do_dia(cartao: Conta, dia: date) -> tuple[int, int]:
    ano, mes = dia.year, dia.month
    for passo in range(-1, 3):
        a, m = somar_meses(ano, mes, passo)
        inicio, fechamento, _ = datas_fatura(cartao, a, m)
        if inicio <= dia < fechamento:
            return a, m
    return ano, mes


def fatura(con: sqlite3.Connection, cartao: Conta, ano: int, mes: int) -> Fatura:
    inicio, fechamento, vencimento = datas_fatura(cartao, ano, mes)
    repo = RepositorioMovimentacoes(con)
    compras = repo._listar(
        "AND m.conta_id = ? AND m.tipo IN ('despesa', 'receita') "
        "AND (m.fatura = ? OR (m.fatura IS NULL AND m.data >= ? AND m.data < ?))",
        [cartao.id, f"{ano}-{mes:02d}", inicio.isoformat(), fechamento.isoformat()],
    )
    _, proximo_fechamento, _ = datas_fatura(cartao, *somar_meses(ano, mes, 1))
    pagamentos = repo._listar(
        "AND m.tipo = 'transferencia' AND m.conta_destino_id = ? AND m.data >= ? AND m.data < ?",
        [cartao.id, fechamento.isoformat(), proximo_fechamento.isoformat()],
    )
    return Fatura(cartao, ano, mes, inicio, fechamento, vencimento, compras, pagamentos)


def fatura_atual(con: sqlite3.Connection, cartao: Conta, hoje: date | None = None) -> tuple[int, int]:
    return fatura_do_dia(cartao, hoje or date.today())


def proximas(con: sqlite3.Connection, cartao: Conta, ano: int, mes: int, quantidade: int = 6) -> list[Fatura]:
    return [fatura(con, cartao, *somar_meses(ano, mes, i)) for i in range(1, quantidade + 1)]


def divida(con: sqlite3.Connection, cartao: Conta, ate: date | None = None) -> int:
    limite = (ate or date.today()) + timedelta(days=1)
    linha = con.execute(
        """
        SELECT
          COALESCE((SELECT SUM(valor) FROM movimentacao WHERE excluido = 0 AND conta_id = ? AND tipo = 'despesa' AND data < ?), 0)
        - COALESCE((SELECT SUM(valor) FROM movimentacao WHERE excluido = 0 AND conta_id = ? AND tipo = 'receita' AND data < ?), 0)
        - COALESCE((SELECT SUM(valor) FROM movimentacao WHERE excluido = 0 AND conta_destino_id = ? AND tipo = 'transferencia' AND data < ?), 0)
        """,
        (cartao.id, limite.isoformat()) * 3,
    ).fetchone()[0]
    return linha - (cartao.saldo_inicial or 0)


def comprometido(con: sqlite3.Connection, cartao: Conta) -> int:
    linha = con.execute(
        """
        SELECT
          COALESCE((SELECT SUM(valor) FROM movimentacao WHERE excluido = 0 AND conta_id = ? AND tipo = 'despesa'), 0)
        - COALESCE((SELECT SUM(valor) FROM movimentacao WHERE excluido = 0 AND conta_id = ? AND tipo = 'receita'), 0)
        - COALESCE((SELECT SUM(valor) FROM movimentacao WHERE excluido = 0 AND conta_destino_id = ? AND tipo = 'transferencia'), 0)
        """,
        (cartao.id,) * 3,
    ).fetchone()[0]
    return linha - (cartao.saldo_inicial or 0)


def pagar(con: sqlite3.Connection, f: Fatura, conta_id: str, valor: int, data: str) -> Movimentacao:
    return RepositorioMovimentacoes(con).salvar(
        Movimentacao(
            tipo="transferencia",
            valor=valor,
            data=data,
            conta_id=conta_id,
            conta_destino_id=f.cartao.id,
            descricao=f"Pagamento da {f.nome.lower()}",
        )
    )


def ajustar_pagamentos_sem_fatura(con: sqlite3.Connection, cartao: Conta) -> int:
    repo = RepositorioMovimentacoes(con)
    categoria = con.execute(
        "SELECT id FROM categoria WHERE nome = 'Fatura do cartão' AND tipo = 'despesa' AND excluido = 0"
    ).fetchone()
    convertidos = 0
    for m in repo.listar():
        if m.tipo != "transferencia" or m.conta_destino_id != cartao.id:
            continue
        ano, mes = somar_meses(*fatura_do_dia(cartao, date.fromisoformat(m.data)), -1)
        if fatura(con, cartao, ano, mes).compras:
            continue
        m.tipo = "despesa"
        m.conta_destino_id = None
        m.categoria_id = categoria["id"] if categoria else None
        m.descricao = "Fatura do cartão (sem detalhes)"
        repo.salvar(m)
        convertidos += 1
    return convertidos
