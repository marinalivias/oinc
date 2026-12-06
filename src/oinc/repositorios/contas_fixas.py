import calendar
from datetime import date

from oinc.erros import ErroValidacao
from oinc.modelos import METODOS, ContaFixa, Movimentacao
from oinc.repositorios.base import Repositorio
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.util import intervalo_mes


class RepositorioContasFixas(Repositorio[ContaFixa]):
    tabela = "conta_fixa"
    modelo = ContaFixa
    ordem = "dia, descricao"

    def validar(self, fixa: ContaFixa) -> None:
        fixa.descricao = fixa.descricao.strip()
        if not fixa.descricao:
            raise ErroValidacao("Informe o nome da conta fixa")
        if not isinstance(fixa.valor, int) or fixa.valor <= 0:
            raise ErroValidacao("O valor precisa ser maior que zero")
        if not 1 <= int(fixa.dia) <= 31:
            raise ErroValidacao("O dia precisa ser entre 1 e 31")
        if fixa.metodo is not None and fixa.metodo not in METODOS:
            raise ErroValidacao("Método de pagamento inválido")
        if not fixa.categoria_id:
            raise ErroValidacao("Escolha uma categoria")
        if not fixa.conta_id:
            raise ErroValidacao("Escolha uma conta")
        if fixa.parcela_total is not None:
            if fixa.parcela_total < 1:
                raise ErroValidacao("O número de parcelas precisa ser maior que zero")
            if not fixa.inicio:
                raise ErroValidacao("Informe em que parcela você está")
        if fixa.reajuste_valor is not None:
            if fixa.reajuste_valor <= 0:
                raise ErroValidacao("O novo valor precisa ser maior que zero")
            if not fixa.reajuste_inicio:
                raise ErroValidacao("Informe a partir de quando muda o valor")

    def ativas(self, ano: int | None = None, mes: int | None = None) -> list[ContaFixa]:
        fixas = [f for f in self.listar() if f.ativa]
        if ano is None:
            return fixas
        return [f for f in fixas if f.vale_no_mes(ano, mes)]

    def valor_estimado(self, fixa: ContaFixa, ano: int | None = None, mes: int | None = None) -> int:
        if ano is None:
            hoje = date.today()
            ano, mes = hoje.year, hoje.month
        if fixa.reajustada(ano, mes):
            return fixa.reajuste_valor
        if not fixa.valor_variavel:
            return fixa.valor
        linhas = self.con.execute(
            "SELECT valor FROM movimentacao WHERE excluido = 0 AND fixa_id = ? ORDER BY data DESC LIMIT 3",
            (fixa.id,),
        ).fetchall()
        return sum(l["valor"] for l in linhas) // len(linhas) if linhas else fixa.valor

    def total_mes(self, ano: int, mes: int) -> int:
        return sum(self.valor_estimado(f, ano, mes) for f in self.ativas(ano, mes))

    def total_mensal(self) -> int:
        return sum(self.valor_estimado(f) for f in self.ativas())

    def pagamento(self, fixa_id: str, ano: int, mes: int) -> str | None:
        inicio, fim = intervalo_mes(ano, mes)
        linha = self.con.execute(
            "SELECT id FROM movimentacao WHERE excluido = 0 AND fixa_id = ? AND data >= ? AND data < ? LIMIT 1",
            (fixa_id, inicio, fim),
        ).fetchone()
        return linha["id"] if linha else None

    def situacao_mes(self, ano: int, mes: int) -> list[tuple[ContaFixa, str | None]]:
        return [(f, self.pagamento(f.id, ano, mes)) for f in self.ativas(ano, mes)]

    def pagar(self, fixa: ContaFixa, ano: int, mes: int, valor: int | None = None) -> Movimentacao:
        if self.pagamento(fixa.id, ano, mes):
            raise ErroValidacao("Essa conta já está paga neste mês")
        dia = min(fixa.dia, calendar.monthrange(ano, mes)[1])
        mov = Movimentacao(
            tipo="despesa",
            valor=valor or self.valor_estimado(fixa, ano, mes),
            data=date(ano, mes, dia).isoformat(),
            conta_id=fixa.conta_id,
            descricao=fixa.descricao,
            categoria_id=fixa.categoria_id,
            metodo=fixa.metodo,
            fixa_id=fixa.id,
        )
        return RepositorioMovimentacoes(self.con).salvar(mov)

    def desfazer(self, fixa_id: str, ano: int, mes: int) -> None:
        mov_id = self.pagamento(fixa_id, ano, mes)
        if mov_id:
            RepositorioMovimentacoes(self.con).excluir(mov_id)
