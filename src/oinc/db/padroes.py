import sqlite3
import uuid

from oinc.util import agora

NAMESPACE = uuid.UUID("6f1c2d4e-8a3b-4c5d-9e7f-1a2b3c4d5e6f")

CATEGORIAS = [
    ("despesa", "Moradia", "#A89BE6", ["Aluguel", "Contas da casa", "Manutencao"]),
    ("despesa", "Alimentacao", "#F5B66B", ["Mercado", "Restaurante", "Delivery"]),
    ("despesa", "Transporte", "#7DB4E6", ["Combustivel", "Aplicativo", "Transporte publico"]),
    ("despesa", "Saude", "#F29A7E", ["Farmacia", "Consultas", "Plano de saude"]),
    ("despesa", "Educacao", "#C58BD9", ["Faculdade", "Cursos", "Livros"]),
    ("despesa", "Lazer", "#E88AA8", ["Passeios", "Viagens", "Jogos"]),
    ("despesa", "Assinaturas", "#6CCBB8", []),
    ("despesa", "Compras", "#C49A84", ["Roupas", "Eletronicos"]),
    ("despesa", "Outros gastos", "#A8A0A6", []),
    ("receita", "Salario", "#7CC79A", []),
    ("receita", "Renda extra", "#EBC860", []),
    ("receita", "Rendimentos", "#6CCBB8", []),
    ("receita", "Outras receitas", "#A8A0A6", []),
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
