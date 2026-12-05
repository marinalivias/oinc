from oinc.erros import ErroValidacao
from oinc.modelos import TIPOS_MOVIMENTACAO, Movimentacao
from oinc.repositorios.base import Repositorio
from oinc.util import intervalo_mes


class RepositorioMovimentacoes(Repositorio[Movimentacao]):
    tabela = "movimentacao"
    modelo = Movimentacao
    ordem = "data DESC, criado_em DESC"

    def validar(self, mov: Movimentacao) -> None:
        mov.descricao = (mov.descricao or "").strip()
        if mov.tipo not in TIPOS_MOVIMENTACAO:
            raise ErroValidacao("Tipo de lançamento inválido")
        if not isinstance(mov.valor, int) or mov.valor <= 0:
            raise ErroValidacao("O valor precisa ser maior que zero")
        if not mov.data:
            raise ErroValidacao("Informe a data")
        if not self._conta_ativa(mov.conta_id):
            raise ErroValidacao("Escolha uma conta")
        if mov.tipo == "transferencia":
            if not mov.conta_destino_id or not self._conta_ativa(mov.conta_destino_id):
                raise ErroValidacao("Escolha a conta de destino")
            if mov.conta_destino_id == mov.conta_id:
                raise ErroValidacao("A conta de destino precisa ser diferente da conta de origem")
            mov.categoria_id = None
        else:
            mov.conta_destino_id = None
            if not mov.categoria_id:
                raise ErroValidacao("Escolha uma categoria")
            linha = self.con.execute(
                "SELECT tipo FROM categoria WHERE id = ? AND excluido = 0", (mov.categoria_id,)
            ).fetchone()
            if linha is None or linha["tipo"] != mov.tipo:
                raise ErroValidacao("Essa categoria não combina com o tipo do lançamento")

    def _conta_ativa(self, id: str | None) -> bool:
        if not id:
            return False
        return self.con.execute(
            "SELECT 1 FROM conta WHERE id = ? AND excluido = 0", (id,)
        ).fetchone() is not None

    def listar_mes(self, ano: int, mes: int, conta_id: str | None = None) -> list[dict]:
        inicio, fim = intervalo_mes(ano, mes)
        sql = """
            SELECT m.*, c.nome AS conta_nome, d.nome AS conta_destino_nome,
                   cat.nome AS categoria_nome, cat.cor AS categoria_cor, cat.icone AS categoria_icone, pai.nome AS categoria_pai_nome
            FROM movimentacao m
            JOIN conta c ON c.id = m.conta_id
            LEFT JOIN conta d ON d.id = m.conta_destino_id
            LEFT JOIN categoria cat ON cat.id = m.categoria_id
            LEFT JOIN categoria pai ON pai.id = cat.pai_id
            WHERE m.excluido = 0 AND m.data >= ? AND m.data < ?
        """
        parametros: list = [inicio, fim]
        if conta_id:
            sql += " AND (m.conta_id = ? OR m.conta_destino_id = ?)"
            parametros += [conta_id, conta_id]
        sql += " ORDER BY m.data DESC, m.criado_em DESC"
        return [dict(l) for l in self.con.execute(sql, parametros).fetchall()]
