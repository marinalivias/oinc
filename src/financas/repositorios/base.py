import sqlite3
from dataclasses import asdict, fields
from typing import Generic, TypeVar

from financas.util import agora

T = TypeVar("T")


class Repositorio(Generic[T]):
    tabela: str
    modelo: type
    ordem: str = "nome"

    def __init__(self, con: sqlite3.Connection):
        self.con = con

    def _para_modelo(self, linha: sqlite3.Row) -> T:
        nomes = {f.name for f in fields(self.modelo)}
        return self.modelo(**{k: linha[k] for k in linha.keys() if k in nomes})

    def listar(self) -> list[T]:
        linhas = self.con.execute(
            f"SELECT * FROM {self.tabela} WHERE excluido = 0 ORDER BY {self.ordem}"
        ).fetchall()
        return [self._para_modelo(l) for l in linhas]

    def obter(self, id: str) -> T | None:
        linha = self.con.execute(
            f"SELECT * FROM {self.tabela} WHERE id = ? AND excluido = 0", (id,)
        ).fetchone()
        return self._para_modelo(linha) if linha else None

    def validar(self, item: T) -> None:
        pass

    def salvar(self, item: T) -> T:
        self.validar(item)
        dados = asdict(item)
        momento = agora()
        existe = self.con.execute(
            f"SELECT 1 FROM {self.tabela} WHERE id = ?", (dados["id"],)
        ).fetchone()
        with self.con:
            if existe:
                colunas = [c for c in dados if c != "id"]
                atribuicoes = ", ".join(f"{c} = ?" for c in colunas)
                self.con.execute(
                    f"UPDATE {self.tabela} SET {atribuicoes}, atualizado_em = ?, excluido = 0 WHERE id = ?",
                    [dados[c] for c in colunas] + [momento, dados["id"]],
                )
            else:
                colunas = list(dados) + ["criado_em", "atualizado_em"]
                marcadores = ", ".join("?" for _ in colunas)
                self.con.execute(
                    f"INSERT INTO {self.tabela} ({', '.join(colunas)}) VALUES ({marcadores})",
                    list(dados.values()) + [momento, momento],
                )
        return item

    def excluir(self, id: str) -> None:
        with self.con:
            self.con.execute(
                f"UPDATE {self.tabela} SET excluido = 1, atualizado_em = ? WHERE id = ?",
                (agora(), id),
            )
