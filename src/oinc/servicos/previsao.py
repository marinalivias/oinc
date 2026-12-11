import sqlite3
from dataclasses import dataclass, field
from datetime import date

from oinc.repositorios.cofrinhos import RepositorioCofrinhos
from oinc.repositorios.contas import RepositorioContas
from oinc.servicos.cartao import divida
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.servicos.saldo import cofrinhos_no_saldo, resumo_mes, saldo_total, saldos_por_conta
from oinc.util import MESES, intervalo_mes, somar_meses

TIPOS_AJUSTE = {
    "corte": "Gastar menos com uma categoria",
    "gasto": "Uma compra à vista",
    "parcelado": "Uma compra parcelada",
    "renda": "Mudança na renda mensal",
    "fixa": "Uma nova conta fixa",
}


@dataclass
class Ajuste:
    tipo: str
    valor: int
    mes: int = 1
    parcelas: int = 1
    categoria_id: str | None = None
    descricao: str = ""

    def texto(self, nome_categoria: str | None = None) -> str:
        from oinc.util import formatar

        if self.tipo == "corte":
            return f"Gastar {self.valor}% menos com {nome_categoria or 'a categoria'}"
        if self.tipo == "gasto":
            return f"{self.descricao or 'Compra'} de {formatar(self.valor)} daqui a {self.mes} mês(es)"
        if self.tipo == "parcelado":
            return f"{self.descricao or 'Compra'} de {formatar(self.valor)} em {self.parcelas}x"
        if self.tipo == "renda":
            return f"Renda {'+' if self.valor >= 0 else '-'}{formatar(abs(self.valor))} por mês"
        return f"{self.descricao or 'Conta fixa'} de {formatar(self.valor)} por mês"


@dataclass
class Base:
    receitas: int
    variaveis: int
    por_categoria: dict[str, int]
    meses: int
    salario: int = 0
    extras: int = 0


@dataclass
class MesPrevisto:
    ano: int
    mes: int
    entradas: int
    saidas: int
    saldo: int
    partes: dict[str, int] = field(default_factory=dict)
    inicio: int = 0

    @property
    def nome(self) -> str:
        return f"{MESES[self.mes - 1][:3]}/{str(self.ano)[2:]}"


def base_mensal(con: sqlite3.Connection, hoje: date | None = None, meses: int = 3) -> Base:
    hoje = hoje or date.today()
    receitas = variaveis = salario = extras = 0
    por_categoria: dict[str, int] = {}
    usados = 0
    for i in range(1, meses + 1):
        ano, mes = somar_meses(hoje.year, hoje.month, -i)
        inicio, fim = intervalo_mes(ano, mes)
        linha = con.execute(
            """
            SELECT COALESCE(SUM(CASE WHEN tipo = 'receita' AND grupo_id IS NULL THEN valor END), 0) AS r,
                   COALESCE(SUM(CASE WHEN tipo = 'despesa' AND fixa_id IS NULL AND grupo_id IS NULL THEN valor END), 0) AS v,
                   COUNT(*) AS n
            FROM movimentacao WHERE excluido = 0 AND data >= ? AND data < ?
            """,
            (inicio, fim),
        ).fetchone()
        if not linha["n"]:
            continue
        usados += 1
        receitas += linha["r"]
        variaveis += linha["v"]
        renda = con.execute(
            """
            SELECT COALESCE(SUM(CASE WHEN COALESCE(pai.nome, cat.nome) = 'Salário' THEN m.valor END), 0) AS salario,
                   COALESCE(SUM(CASE WHEN COALESCE(pai.nome, cat.nome) NOT IN ('Salário', 'Estornos') THEN m.valor END), 0) AS extras
            FROM movimentacao m
            LEFT JOIN categoria cat ON cat.id = m.categoria_id
            LEFT JOIN categoria pai ON pai.id = cat.pai_id
            WHERE m.excluido = 0 AND m.tipo = 'receita' AND m.data >= ? AND m.data < ?
            """,
            (inicio, fim),
        ).fetchone()
        salario += renda["salario"]
        extras += renda["extras"]
        for c in con.execute(
            """
            SELECT COALESCE(cat.pai_id, cat.id) AS id, SUM(m.valor) AS total
            FROM movimentacao m JOIN categoria cat ON cat.id = m.categoria_id
            WHERE m.excluido = 0 AND m.tipo = 'despesa' AND m.fixa_id IS NULL AND m.grupo_id IS NULL
              AND m.data >= ? AND m.data < ?
            GROUP BY 1
            """,
            (inicio, fim),
        ).fetchall():
            por_categoria[c["id"]] = por_categoria.get(c["id"], 0) + c["total"]
    if not usados:
        resumo = resumo_mes(con, hoje.year, hoje.month)
        return Base(resumo.receitas, 0, {}, 0)
    return Base(
        receitas // usados,
        variaveis // usados,
        {k: v // usados for k, v in por_categoria.items()},
        usados,
        salario // usados,
        extras // usados,
    )


def recebido_no_mes(con: sqlite3.Connection, ano: int, mes: int, ate: str) -> tuple[int, int]:
    inicio, _ = intervalo_mes(ano, mes)
    linha = con.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN COALESCE(pai.nome, cat.nome) = 'Salário' THEN m.valor END), 0) AS salario,
               COALESCE(SUM(CASE WHEN COALESCE(pai.nome, cat.nome) NOT IN ('Salário', 'Estornos') THEN m.valor END), 0) AS extras
        FROM movimentacao m
        LEFT JOIN categoria cat ON cat.id = m.categoria_id
        LEFT JOIN categoria pai ON pai.id = cat.pai_id
        WHERE m.excluido = 0 AND m.tipo = 'receita' AND m.data >= ? AND m.data < ?
        """,
        (inicio, ate),
    ).fetchone()
    return linha["salario"], linha["extras"]


def _agendado(con: sqlite3.Connection, inicio: str, fim: str) -> tuple[int, int]:
    linha = con.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN tipo = 'receita' THEN valor END), 0) AS r,
               COALESCE(SUM(CASE WHEN tipo = 'despesa' THEN valor END), 0) AS d
        FROM movimentacao WHERE excluido = 0 AND data >= ? AND data < ?
        """,
        (inicio, fim),
    ).fetchone()
    return linha["r"], linha["d"]


def _efeito_ajustes(ajustes: list[Ajuste], indice: int, base: Base) -> tuple[int, int]:
    entradas = saidas = 0
    for a in ajustes:
        if a.tipo == "renda" and indice >= max(a.mes, 1):
            entradas += a.valor
        elif a.tipo == "fixa" and indice >= max(a.mes, 1):
            saidas += a.valor
        elif a.tipo == "corte" and indice >= 1 and a.categoria_id:
            saidas -= base.por_categoria.get(a.categoria_id, 0) * a.valor // 100
        elif a.tipo == "gasto" and indice == a.mes:
            saidas += a.valor
        elif a.tipo == "parcelado" and a.mes <= indice < a.mes + max(a.parcelas, 1):
            parcela, sobra = divmod(a.valor, max(a.parcelas, 1))
            saidas += parcela + (sobra if indice == a.mes else 0)
    return entradas, saidas


def projetar(
    con: sqlite3.Connection,
    meses: int = 6,
    ajustes: list[Ajuste] | None = None,
    hoje: date | None = None,
    somar_cofrinhos: bool = True,
    renda: int | None = None,
    contar_extras: bool = False,
) -> list[MesPrevisto]:
    hoje = hoje or date.today()
    ajustes = ajustes or []
    base = base_mensal(con, hoje)
    salario = base.salario if renda is None else renda
    fixas = RepositorioContasFixas(con)
    cofrinhos = RepositorioCofrinhos(con)
    amanha_iso = date.fromordinal(hoje.toordinal() + 1).isoformat()
    saldo = saldo_total(con, ate=amanha_iso)
    if somar_cofrinhos:
        no_saldo = sum(v for _, v in cofrinhos_no_saldo(con, amanha_iso).values())
        saldo += cofrinhos.total_guardado() - no_saldo
    previstos = []
    por_conta = saldos_por_conta(con, ate=amanha_iso)
    rendendo = {
        c.id: [max(por_conta.get(c.id, 0), 0), c.rendimento]
        for c in RepositorioContas(con).listar()
        if c.rendimento and por_conta.get(c.id, 0) > 0
    }
    if somar_cofrinhos:
        for c in cofrinhos.listar():
            guardado = cofrinhos.guardado(c.id)
            if c.rendimento and guardado > 0:
                rendendo[c.id] = [guardado, c.rendimento]

    for indice in range(0, meses + 1):
        ano, mes = somar_meses(hoje.year, hoje.month, indice)
        inicio, fim = intervalo_mes(ano, mes)
        partes: dict[str, int] = {}
        if indice == 0:
            agendado_r, agendado_d = _agendado(con, amanha_iso, fim)
            recebido_salario, recebido_extras = recebido_no_mes(con, ano, mes, amanha_iso)
            partes["Salário"] = 0 if recebido_salario >= salario * 0.5 else max(salario - recebido_salario, 0)
            partes["Outras entradas"] = max(base.extras - recebido_extras, 0) if contar_extras else 0
            partes["Já agendado para entrar"] = agendado_r
            feitas_var = con.execute(
                "SELECT COALESCE(SUM(valor), 0) FROM movimentacao WHERE excluido = 0 AND tipo = 'despesa' "
                "AND fixa_id IS NULL AND grupo_id IS NULL AND data >= ? AND data < ?",
                (inicio, amanha_iso),
            ).fetchone()[0]
            partes["Fatura do cartão"] = sum(max(divida(con, c, hoje), 0) for c in RepositorioContas(con).cartoes())
            partes["Contas fixas"] = sum(fixas.valor_estimado(f, ano, mes) for f, pago in fixas.situacao_mes(ano, mes) if not pago)
            partes["Parcelas"] = agendado_d
            partes["Gastos do dia a dia"] = max(base.variaveis - feitas_var, 0)
        else:
            agendado_r, agendado_d = _agendado(con, inicio, fim)
            partes["Salário"] = salario
            partes["Outras entradas"] = base.extras if contar_extras else 0
            partes["Já agendado para entrar"] = agendado_r
            partes["Contas fixas"] = fixas.total_mes(ano, mes)
            partes["Parcelas"] = agendado_d
            partes["Gastos do dia a dia"] = base.variaveis
        if not somar_cofrinhos:
            reserva = 0
            for c in cofrinhos.listar():
                valor = cofrinhos.por_mes(c, hoje)
                if valor and c.prazo and (ano, mes) <= tuple(map(int, c.prazo.split("-")[:2])):
                    reserva += valor
            if reserva:
                partes["Guardar nos cofrinhos"] = reserva
        if indice > 0 and rendendo:
            rendeu = 0
            for valores in rendendo.values():
                ganho = round(valores[0] * valores[1] / 100)
                valores[0] += ganho
                rendeu += ganho
            if rendeu:
                partes["Rendimentos"] = rendeu
        extra_entrada, extra_saida = _efeito_ajustes(ajustes, indice, base)
        if extra_entrada:
            partes["Simulação (entra)"] = extra_entrada
        if extra_saida:
            partes["Simulação (sai)"] = extra_saida
        entradas = sum(v for k, v in partes.items() if k in ENTRADAS)
        saidas = sum(v for k, v in partes.items() if k not in ENTRADAS)
        inicio_mes = saldo
        saldo += entradas - saidas
        previstos.append(MesPrevisto(ano, mes, entradas, saidas, saldo, partes, inicio_mes))
    return previstos


ENTRADAS = {"Salário", "Outras entradas", "Rendimentos", "Já agendado para entrar", "Simulação (entra)"}
