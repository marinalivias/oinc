from datetime import date

from oinc.erros import ErroValidacao
from oinc.modelos import Cofrinho, Movimentacao, MovimentoCofrinho
from oinc.repositorios.base import Repositorio
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes


class RepositorioCofrinhos(Repositorio[Cofrinho]):
    tabela = "cofrinho"
    modelo = Cofrinho

    def validar(self, cofrinho: Cofrinho) -> None:
        cofrinho.nome = cofrinho.nome.strip()
        if not cofrinho.nome:
            raise ErroValidacao("Dê um nome ao cofrinho")
        if not isinstance(cofrinho.meta, int) or cofrinho.meta <= 0:
            raise ErroValidacao("A meta precisa ser maior que zero")
        if not cofrinho.rendimento:
            cofrinho.rendimento = None
        elif not 0 < cofrinho.rendimento <= 5:
            raise ErroValidacao("O rendimento precisa ficar entre 0 e 5% ao mês")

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

    def movimentar(
        self, cofrinho_id: str, conta_id: str, valor: int, data: str, afeta_conta: bool = True
    ) -> MovimentoCofrinho:
        if valor == 0:
            raise ErroValidacao("Informe um valor")
        if valor < 0 and -valor > self.guardado(cofrinho_id):
            raise ErroValidacao("Não dá para tirar mais do que tem guardado")
        if not conta_id:
            raise ErroValidacao("Escolha uma conta")
        return RepositorioMovimentosCofrinho(self.con).salvar(
            MovimentoCofrinho(
                cofrinho_id=cofrinho_id, conta_id=conta_id, valor=valor, data=data, afeta_conta=1 if afeta_conta else 0
            )
        )

    def atualizar_saldo(self, cofrinho_id: str, saldo_real: int, conta_id: str, data: str, rendimento: bool = True) -> int:
        diferenca = saldo_real - self.guardado(cofrinho_id)
        if diferenca == 0:
            return 0
        cofrinho = self.obter(cofrinho_id)
        RepositorioMovimentosCofrinho(self.con).salvar(
            MovimentoCofrinho(
                cofrinho_id=cofrinho_id,
                conta_id=conta_id,
                valor=diferenca,
                data=data,
                afeta_conta=1 if rendimento else 0,
            )
        )
        if rendimento:
            categorias = {(c.nome, c.tipo): c.id for c in RepositorioCategorias(self.con).listar()}
            tipo = "receita" if diferenca > 0 else "despesa"
            categoria = categorias.get(("Rendimentos", "receita")) if diferenca > 0 else categorias.get(("Outros gastos", "despesa"))
            RepositorioMovimentacoes(self.con).salvar(
                Movimentacao(
                    tipo=tipo,
                    valor=abs(diferenca),
                    data=data,
                    conta_id=conta_id,
                    descricao=f"{'Rendimento' if diferenca > 0 else 'Ajuste'} da caixinha {cofrinho.nome}",
                    categoria_id=categoria,
                )
            )
        return diferenca

    def zerar(self, cofrinho_id: str, conta_id: str, data: str, devolver: bool = True) -> int:
        guardado = self.guardado(cofrinho_id)
        if guardado == 0:
            return 0
        self.movimentar(cofrinho_id, conta_id, -guardado, data, afeta_conta=devolver)
        return guardado

    def conta_usual(self, cofrinho_id: str) -> str | None:
        linha = self.con.execute(
            "SELECT conta_id FROM cofrinho_movimento WHERE excluido = 0 AND cofrinho_id = ? ORDER BY data DESC LIMIT 1",
            (cofrinho_id,),
        ).fetchone()
        return linha["conta_id"] if linha else None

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
