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

    def ativas(self) -> list[ContaFixa]:
        return [f for f in self.listar() if f.ativa]

    def total_mensal(self) -> int:
        return sum(f.valor for f in self.ativas())

    def pagamento(self, fixa_id: str, ano: int, mes: int) -> str | None:
        inicio, fim = intervalo_mes(ano, mes)
        linha = self.con.execute(
            "SELECT id FROM movimentacao WHERE excluido = 0 AND fixa_id = ? AND data >= ? AND data < ? LIMIT 1",
            (fixa_id, inicio, fim),
        ).fetchone()
        return linha["id"] if linha else None

    def situacao_mes(self, ano: int, mes: int) -> list[tuple[ContaFixa, str | None]]:
        return [(f, self.pagamento(f.id, ano, mes)) for f in self.ativas()]

    def pagar(self, fixa: ContaFixa, ano: int, mes: int, valor: int | None = None) -> Movimentacao:
        if self.pagamento(fixa.id, ano, mes):
            raise ErroValidacao("Essa conta já está paga neste mês")
        dia = min(fixa.dia, calendar.monthrange(ano, mes)[1])
        mov = Movimentacao(
            tipo="despesa",
            valor=valor or fixa.valor,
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
