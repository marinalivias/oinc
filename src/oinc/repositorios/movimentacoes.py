from oinc.erros import ErroValidacao
import calendar
from dataclasses import replace
from datetime import date

from oinc.modelos import METODOS, TIPOS_MOVIMENTACAO, Movimentacao
from oinc.repositorios.base import Repositorio
from oinc.util import intervalo_mes, novo_id, somar_meses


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
        if mov.metodo is not None and mov.metodo not in METODOS:
            raise ErroValidacao("Método de pagamento inválido")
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

    def salvar_parcelado(self, mov: Movimentacao, parcelas: int) -> list[Movimentacao]:
        if parcelas <= 1:
            return [self.salvar(mov)]
        if parcelas > 72:
            raise ErroValidacao("Use no máximo 72 parcelas")
        self.validar(mov)
        base, sobra = divmod(mov.valor, parcelas)
        if base == 0:
            raise ErroValidacao("O valor é pequeno demais para tantas parcelas")
        inicio = date.fromisoformat(mov.data)
        grupo = novo_id()
        criadas = []
        for numero in range(1, parcelas + 1):
            ano, mes = somar_meses(inicio.year, inicio.month, numero - 1)
            dia = min(inicio.day, calendar.monthrange(ano, mes)[1])
            parcela = replace(
                mov,
                id=mov.id if numero == 1 else novo_id(),
                valor=base + (sobra if numero == 1 else 0),
                data=date(ano, mes, dia).isoformat(),
                grupo_id=grupo,
                parcela_numero=numero,
                parcela_total=parcelas,
            )
            criadas.append(self.salvar(parcela))
        return criadas

    def excluir_grupo(self, grupo_id: str) -> None:
        for linha in self.con.execute(
            "SELECT id FROM movimentacao WHERE grupo_id = ? AND excluido = 0", (grupo_id,)
        ).fetchall():
            self.excluir(linha["id"])

    def sugestao(self, descricao: str) -> dict | None:
        texto = descricao.strip().lower()
        if not texto:
            return None
        sql = """
            SELECT tipo, categoria_id, conta_id, metodo FROM movimentacao
            WHERE excluido = 0 AND tipo <> 'transferencia' AND {condicao}
            ORDER BY data DESC, criado_em DESC LIMIT 1
        """
        linha = self.con.execute(sql.format(condicao="lower(descricao) = ?"), (texto,)).fetchone()
        if linha is None:
            primeira = texto.split()[0]
            if len(primeira) >= 3:
                linha = self.con.execute(
                    sql.format(condicao="lower(descricao) LIKE ?"), (f"{primeira}%",)
                ).fetchone()
        return dict(linha) if linha else None

    def buscar(self, texto: str, limite: int = 200) -> list[dict]:
        return self._listar("AND (lower(m.descricao) LIKE ? OR lower(cat.nome) LIKE ?)", [f"%{texto.lower()}%"] * 2, limite)

    def _listar(self, filtro: str, parametros: list, limite: int | None = None) -> list[dict]:
        sql = f"""
            SELECT m.*, c.nome AS conta_nome, d.nome AS conta_destino_nome,
                   cat.nome AS categoria_nome, cat.cor AS categoria_cor, cat.icone AS categoria_icone,
                   pai.nome AS categoria_pai_nome, cat.pai_id AS categoria_pai_id
            FROM movimentacao m
            JOIN conta c ON c.id = m.conta_id
            LEFT JOIN conta d ON d.id = m.conta_destino_id
            LEFT JOIN categoria cat ON cat.id = m.categoria_id
            LEFT JOIN categoria pai ON pai.id = cat.pai_id
            WHERE m.excluido = 0 {filtro}
            ORDER BY m.data DESC, m.criado_em DESC
        """
        if limite:
            sql += f" LIMIT {int(limite)}"
        return [dict(l) for l in self.con.execute(sql, parametros).fetchall()]

    def listar_categoria(self, categoria_id: str, ano: int, mes: int) -> list[dict]:
        inicio, fim = intervalo_mes(ano, mes)
        return self._listar(
            "AND m.data >= ? AND m.data < ? AND (cat.id = ? OR cat.pai_id = ?)",
            [inicio, fim, categoria_id, categoria_id],
        )

    def listar_mes(self, ano: int, mes: int, conta_id: str | None = None) -> list[dict]:
        inicio, fim = intervalo_mes(ano, mes)
        sql = """
            SELECT m.*, c.nome AS conta_nome, d.nome AS conta_destino_nome,
                   cat.nome AS categoria_nome, cat.cor AS categoria_cor, cat.icone AS categoria_icone, pai.nome AS categoria_pai_nome, cat.pai_id AS categoria_pai_id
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
