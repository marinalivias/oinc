import sqlite3
import uuid

from oinc.util import agora

NAMESPACE = uuid.UUID("6f1c2d4e-8a3b-4c5d-9e7f-1a2b3c4d5e6f")

CATEGORIAS = [
    ("despesa", "Moradia", "#A89BE6", "home_rounded", [
        ("Aluguel", "key_rounded"),
        ("Contas da casa", "receipt_rounded"),
        ("Manutenção", "build_rounded"),
    ]),
    ("despesa", "Alimentação", "#F5B66B", "restaurant_rounded", [
        ("Mercado", "shopping_cart_rounded"),
        ("Restaurante", "restaurant_menu_rounded"),
        ("Delivery", "delivery_dining_rounded"),
    ]),
    ("despesa", "Transporte", "#7DB4E6", "directions_car_rounded", [
        ("Combustível", "local_gas_station_rounded"),
        ("Aplicativo", "local_taxi_rounded"),
        ("Transporte público", "directions_bus_rounded"),
    ]),
    ("despesa", "Saúde", "#F29A7E", "favorite_rounded", [
        ("Farmácia", "medication_rounded"),
        ("Consultas", "medical_services_rounded"),
        ("Plano de saúde", "health_and_safety_rounded"),
    ]),
    ("despesa", "Educação", "#C58BD9", "school_rounded", [
        ("Faculdade", "school_rounded"),
        ("Cursos", "lightbulb_rounded"),
        ("Livros", "menu_book_rounded"),
    ]),
    ("despesa", "Lazer", "#E88AA8", "celebration_rounded", [
        ("Passeios", "park_rounded"),
        ("Viagens", "flight_rounded"),
        ("Jogos", "sports_esports_rounded"),
    ]),
    ("despesa", "Assinaturas", "#6CCBB8", "subscriptions_rounded", []),
    ("despesa", "Compras", "#C49A84", "shopping_bag_rounded", [
        ("Roupas", "checkroom_rounded"),
        ("Eletrônicos", "devices_rounded"),
    ]),
    ("despesa", "Outros gastos", "#A8A0A6", "more_horiz_rounded", []),
    ("receita", "Salário", "#7CC79A", "work_rounded", []),
    ("receita", "Renda extra", "#EBC860", "auto_awesome_rounded", []),
    ("receita", "Rendimentos", "#6CCBB8", "trending_up_rounded", []),
    ("receita", "Outras receitas", "#A8A0A6", "paid_rounded", []),
]


def id_fixo(*partes: str) -> str:
    return str(uuid.uuid5(NAMESPACE, "/".join(partes)))


def semear(con: sqlite3.Connection) -> None:
    momento = agora()
    sql = (
        "INSERT OR IGNORE INTO categoria (id, nome, tipo, pai_id, cor, icone, criado_em, atualizado_em) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
    )
    with con:
        for tipo, nome, cor, icone, filhas in CATEGORIAS:
            pai = id_fixo("categoria", nome)
            con.execute(sql, (pai, nome, tipo, None, cor, icone, momento, momento))
            for filha, icone_filha in filhas:
                con.execute(
                    sql,
                    (id_fixo("categoria", nome, filha), filha, tipo, pai, cor, icone_filha, momento, momento),
                )
        con.execute(
            "INSERT OR IGNORE INTO conta (id, nome, tipo, saldo_inicial, criado_em, atualizado_em) "
            "VALUES (?, 'Carteira', 'dinheiro', 0, ?, ?)",
            (id_fixo("conta", "Carteira"), momento, momento),
        )
