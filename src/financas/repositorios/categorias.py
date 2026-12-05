import re

from financas.erros import ErroValidacao
from financas.modelos import Categoria
from financas.repositorios.base import Repositorio


class RepositorioCategorias(Repositorio[Categoria]):
    tabela = "categoria"
    modelo = Categoria

    def listar_por_tipo(self, tipo: str) -> list[Categoria]:
        return [c for c in self.listar() if c.tipo == tipo]

    def nome_completo(self, categoria: Categoria) -> str:
        if categoria.pai_id:
            pai = self.obter(categoria.pai_id)
            if pai:
                return f"{pai.nome} / {categoria.nome}"
        return categoria.nome

    def em_arvore(self, tipo: str) -> list[tuple[Categoria, list[Categoria]]]:
        todas = self.listar_por_tipo(tipo)
        raizes = [c for c in todas if c.pai_id is None]
        return [(r, [c for c in todas if c.pai_id == r.id]) for r in raizes]

    def validar(self, categoria: Categoria) -> None:
        categoria.nome = categoria.nome.strip()
        if not categoria.nome:
            raise ErroValidacao("Informe o nome da categoria")
        if categoria.tipo not in ("receita", "despesa"):
            raise ErroValidacao("Tipo de categoria invalido")
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", categoria.cor or ""):
            raise ErroValidacao("Cor invalida")
        if categoria.pai_id:
            if categoria.pai_id == categoria.id:
                raise ErroValidacao("A categoria nao pode ser filha dela mesma")
            pai = self.obter(categoria.pai_id)
            if pai is None:
                raise ErroValidacao("Categoria pai nao encontrada")
            if pai.pai_id is not None:
                raise ErroValidacao("Use no maximo dois niveis de categoria")
            if pai.tipo != categoria.tipo:
                raise ErroValidacao("A categoria pai precisa ser do mesmo tipo")
            tem_filhas = self.con.execute(
                "SELECT 1 FROM categoria WHERE pai_id = ? AND excluido = 0 LIMIT 1", (categoria.id,)
            ).fetchone()
            if tem_filhas:
                raise ErroValidacao("Essa categoria tem subcategorias e nao pode virar subcategoria")

    def excluir(self, id: str) -> None:
        tem_filhas = self.con.execute(
            "SELECT 1 FROM categoria WHERE pai_id = ? AND excluido = 0 LIMIT 1", (id,)
        ).fetchone()
        if tem_filhas:
            raise ErroValidacao("Exclua as subcategorias antes")
        super().excluir(id)
