from financas.erros import ErroValidacao
from financas.modelos import TIPOS_CONTA, Conta
from financas.repositorios.base import Repositorio


class RepositorioContas(Repositorio[Conta]):
    tabela = "conta"
    modelo = Conta

    def validar(self, conta: Conta) -> None:
        conta.nome = conta.nome.strip()
        if not conta.nome:
            raise ErroValidacao("Informe o nome da conta")
        if conta.tipo not in TIPOS_CONTA:
            raise ErroValidacao("Tipo de conta invalido")

    def excluir(self, id: str) -> None:
        usada = self.con.execute(
            "SELECT 1 FROM movimentacao WHERE excluido = 0 AND (conta_id = ? OR conta_destino_id = ?) LIMIT 1",
            (id, id),
        ).fetchone()
        if usada:
            raise ErroValidacao("Essa conta tem movimentacoes. Exclua ou mova as movimentacoes antes.")
        super().excluir(id)
