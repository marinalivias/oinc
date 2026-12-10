from oinc.erros import ErroValidacao
from oinc.modelos import TIPOS_CONTA, Conta
from oinc.repositorios.base import Repositorio


class RepositorioContas(Repositorio[Conta]):
    tabela = "conta"
    modelo = Conta

    def validar(self, conta: Conta) -> None:
        conta.nome = conta.nome.strip()
        if not conta.nome:
            raise ErroValidacao("Informe o nome da conta")
        if conta.tipo not in TIPOS_CONTA:
            raise ErroValidacao("Tipo de conta inválido")
        if conta.tipo == "cartao":
            for dia in (conta.dia_fechamento, conta.dia_vencimento):
                if not dia or not 1 <= int(dia) <= 31:
                    raise ErroValidacao("Informe o dia de fechamento e o dia de vencimento do cartão (de 1 a 31)")
        else:
            conta.dia_fechamento = conta.dia_vencimento = conta.limite = None
        if conta.tipo == "cartao" or not conta.rendimento:
            conta.rendimento = None
        elif not 0 < conta.rendimento <= 5:
            raise ErroValidacao("O rendimento precisa ficar entre 0 e 5% ao mês")

    def cartoes(self) -> list[Conta]:
        return [c for c in self.listar() if c.tipo == "cartao"]

    def excluir(self, id: str) -> None:
        usada = self.con.execute(
            "SELECT 1 FROM movimentacao WHERE excluido = 0 AND (conta_id = ? OR conta_destino_id = ?) LIMIT 1",
            (id, id),
        ).fetchone()
        if usada:
            raise ErroValidacao("Essa conta tem lançamentos. Exclua ou mova os lançamentos antes.")
        super().excluir(id)
