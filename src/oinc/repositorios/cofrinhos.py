from datetime import date

from oinc.erros import ErroValidacao
from oinc.modelos import Cofrinho, MovimentoCofrinho
from oinc.repositorios.base import Repositorio


class RepositorioCofrinhos(Repositorio[Cofrinho]):
    tabela = "cofrinho"
    modelo = Cofrinho

    def validar(self, cofrinho: Cofrinho) -> None:
        cofrinho.nome = cofrinho.nome.strip()
        if not cofrinho.nome:
            raise ErroValidacao("Dê um nome ao cofrinho")
        if not isinstance(cofrinho.meta, int) or cofrinho.meta <= 0:
            raise ErroValidacao("A meta precisa ser maior que zero")

    def guardado(self, cofrinho_id: str) -> int:
        return self.con.execute(
            "SELECT COALESCE(SUM(valor), 0) FROM cofrinho_movimento WHERE excluido = 0 AND cofrinho_id = ?",
            (cofrinho_id,),
        ).fetchone()[0]

    def total_guardado(self) -> int:
        return self.con.execute(
            "SELECT COALESCE(SUM(m.valor), 0) FROM cofrinho_movimento m "
            "JOIN cofrinho c ON c.id = m.cofrinho_id WHERE m.excluido = 0 AND c.excluido = 0"
        ).fetchone()[0]

    def por_mes(self, cofrinho: Cofrinho, hoje: date | None = None) -> int | None:
        if not cofrinho.prazo:
            return None
        hoje = hoje or date.today()
        prazo = date.fromisoformat(cofrinho.prazo)
        meses = (prazo.year - hoje.year) * 12 + prazo.month - hoje.month + 1
        falta = cofrinho.meta - self.guardado(cofrinho.id)
        if falta <= 0:
            return 0
        return -(-falta // max(meses, 1))

    def movimentar(self, cofrinho_id: str, conta_id: str, valor: int, data: str) -> MovimentoCofrinho:
        if valor == 0:
            raise ErroValidacao("Informe um valor")
        if valor < 0 and -valor > self.guardado(cofrinho_id):
            raise ErroValidacao("Não dá para tirar mais do que tem guardado")
        if not conta_id:
            raise ErroValidacao("Escolha uma conta")
        return RepositorioMovimentosCofrinho(self.con).salvar(
            MovimentoCofrinho(cofrinho_id=cofrinho_id, conta_id=conta_id, valor=valor, data=data)
        )

    def excluir(self, id: str) -> None:
        if self.guardado(id) > 0:
            raise ErroValidacao("Tire o dinheiro do cofrinho antes de excluir")
        super().excluir(id)


class RepositorioMovimentosCofrinho(Repositorio[MovimentoCofrinho]):
    tabela = "cofrinho_movimento"
    modelo = MovimentoCofrinho
    ordem = "data DESC, criado_em DESC"

    def do_cofrinho(self, cofrinho_id: str) -> list[MovimentoCofrinho]:
        return [m for m in self.listar() if m.cofrinho_id == cofrinho_id]
