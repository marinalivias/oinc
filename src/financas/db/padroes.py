import sqlite3
import uuid

from financas.util import agora

NAMESPACE = uuid.UUID("6f1c2d4e-8a3b-4c5d-9e7f-1a2b3c4d5e6f")

CATEGORIAS = [
    ("despesa", "Moradia", "#8D6E63", ["Aluguel", "Contas da casa", "Manutencao"]),
    ("despesa", "Alimentacao", "#EF6C00", ["Mercado", "Restaurante", "Delivery"]),
    ("despesa", "Transporte", "#1E88E5", ["Combustivel", "Aplicativo", "Transporte publico"]),
    ("despesa", "Saude", "#E53935", ["Farmacia", "Consultas", "Plano de saude"]),
    ("despesa", "Educacao", "#5E35B1", ["Faculdade", "Cursos", "Livros"]),
    ("despesa", "Lazer", "#D81B60", ["Passeios", "Viagens", "Jogos"]),
    ("despesa", "Assinaturas", "#00897B", []),
    ("despesa", "Compras", "#6D4C41", ["Roupas", "Eletronicos"]),
    ("despesa", "Outros gastos", "#757575", []),
    ("receita", "Salario", "#43A047", []),
    ("receita", "Renda extra", "#7CB342", []),
    ("receita", "Rendimentos", "#00ACC1", []),
    ("receita", "Outras receitas", "#9E9E9E", []),
]


def id_fixo(*partes: str) -> str:
    return str(uuid.uuid5(NAMESPACE, "/".join(partes)))


def semear(con: sqlite3.Connection) -> None:
    momento = agora()
    sql = (
        "INSERT OR IGNORE INTO categoria (id, nome, tipo, pai_id, cor, criado_em, atualizado_em) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)"
    )
    with con:
        for tipo, nome, cor, filhas in CATEGORIAS:
            pai = id_fixo("categoria", nome)
            con.execute(sql, (pai, nome, tipo, None, cor, momento, momento))
            for filha in filhas:
                con.execute(sql, (id_fixo("categoria", nome, filha), filha, tipo, pai, cor, momento, momento))
        con.execute(
            "INSERT OR IGNORE INTO conta (id, nome, tipo, saldo_inicial, criado_em, atualizado_em) "
            "VALUES (?, 'Carteira', 'dinheiro', 0, ?, ?)",
            (id_fixo("conta", "Carteira"), momento, momento),
        )
