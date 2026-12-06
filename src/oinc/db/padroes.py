import sqlite3
import unicodedata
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
        ("Documentos e taxas", "description_rounded"),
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
    ("despesa", "Fatura do cartão", "#8FA6B8", "credit_card_rounded", []),
    ("despesa", "Outros gastos", "#A8A0A6", "more_horiz_rounded", []),
    ("receita", "Salário", "#7CC79A", "work_rounded", []),
    ("receita", "Renda extra", "#EBC860", "auto_awesome_rounded", []),
    ("receita", "Rendimentos", "#6CCBB8", "trending_up_rounded", []),
    ("receita", "Estornos", "#8FA6B8", "undo_rounded", []),
    ("receita", "Outras receitas", "#A8A0A6", "paid_rounded", []),
]


CORES_ANTIGAS = (
    "#8D6E63", "#EF6C00", "#1E88E5", "#E53935", "#5E35B1", "#D81B60", "#00897B",
    "#6D4C41", "#757575", "#43A047", "#7CB342", "#00ACC1", "#9E9E9E", "#607D8B",
)

NOMES_NOVOS = {"Outras receitas": "Outras entradas"}


def id_fixo(*partes: str) -> str:
    return str(uuid.uuid5(NAMESPACE, "/".join(partes)))


def sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def _mesclar(con: sqlite3.Connection, antigo: str, novo: str, momento: str) -> None:
    linha = con.execute("SELECT limite FROM categoria WHERE id = ? AND excluido = 0", (antigo,)).fetchone()
    if linha is None:
        return
    con.execute("UPDATE movimentacao SET categoria_id = ?, atualizado_em = ? WHERE categoria_id = ?", (novo, momento, antigo))
    con.execute("UPDATE conta_fixa SET categoria_id = ?, atualizado_em = ? WHERE categoria_id = ?", (novo, momento, antigo))
    con.execute(
        "UPDATE categoria SET pai_id = ?, atualizado_em = ? WHERE pai_id = ? AND id <> ? AND excluido = 0",
        (novo, momento, antigo, novo),
    )
    if linha["limite"]:
        con.execute("UPDATE categoria SET limite = COALESCE(limite, ?) WHERE id = ?", (linha["limite"], novo))
    con.execute("UPDATE categoria SET excluido = 1, atualizado_em = ? WHERE id = ?", (momento, antigo))


def _arrumar_antigas(con: sqlite3.Connection, momento: str) -> None:
    for _, nome, cor, icone, filhas in CATEGORIAS:
        pai = id_fixo("categoria", nome)
        for antigo in {id_fixo("categoria", sem_acento(nome))} - {pai}:
            _mesclar(con, antigo, pai, momento)
        con.execute(
            "UPDATE categoria SET icone = ?, atualizado_em = ? WHERE id = ? AND icone = 'sell_rounded'", (icone, momento, pai)
        )
        con.execute(
            f"UPDATE categoria SET cor = ?, atualizado_em = ? WHERE id = ? AND cor IN ({','.join('?' * len(CORES_ANTIGAS))})",
            (cor, momento, pai, *CORES_ANTIGAS),
        )
        for filha, icone_filha in filhas:
            nova = id_fixo("categoria", nome, filha)
            antigos = {
                id_fixo("categoria", sem_acento(nome), sem_acento(filha)),
                id_fixo("categoria", sem_acento(nome), filha),
                id_fixo("categoria", nome, sem_acento(filha)),
            } - {nova}
            for antigo in antigos:
                _mesclar(con, antigo, nova, momento)
            con.execute(
                "UPDATE categoria SET icone = ?, atualizado_em = ? WHERE id = ? AND icone = 'sell_rounded'",
                (icone_filha, momento, nova),
            )
            con.execute(
                f"UPDATE categoria SET cor = ?, atualizado_em = ? WHERE id = ? AND cor IN ({','.join('?' * len(CORES_ANTIGAS))})",
                (cor, momento, nova, *CORES_ANTIGAS),
            )
    for antigo, novo in NOMES_NOVOS.items():
        con.execute(
            "UPDATE categoria SET nome = ?, atualizado_em = ? WHERE id = ? AND nome = ?",
            (novo, momento, id_fixo("categoria", antigo), antigo),
        )


PADRAO = "2000-01-01T00:00:00.000+00:00"


def _envelhecer_padroes(con: sqlite3.Connection) -> None:
    ids = [id_fixo("conta", "Carteira")]
    for _, nome, _, _, filhas in CATEGORIAS:
        ids.append(id_fixo("categoria", nome))
        ids += [id_fixo("categoria", nome, filha) for filha, _ in filhas]
    marcas = ", ".join("?" for _ in ids)
    for tabela in ("conta", "categoria"):
        con.execute(
            f"UPDATE {tabela} SET criado_em = ?, atualizado_em = ? "
            f"WHERE id IN ({marcas}) AND criado_em = atualizado_em AND atualizado_em > ?",
            (PADRAO, PADRAO, *ids, PADRAO),
        )


def semear(con: sqlite3.Connection) -> None:
    momento = agora()
    sql = (
        "INSERT OR IGNORE INTO categoria (id, nome, tipo, pai_id, cor, icone, criado_em, atualizado_em) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
    )
    with con:
        for tipo, nome, cor, icone, filhas in CATEGORIAS:
            pai = id_fixo("categoria", nome)
            con.execute(sql, (pai, nome, tipo, None, cor, icone, PADRAO, PADRAO))
            for filha, icone_filha in filhas:
                con.execute(
                    sql,
                    (id_fixo("categoria", nome, filha), filha, tipo, pai, cor, icone_filha, PADRAO, PADRAO),
                )
        _arrumar_antigas(con, momento)
        con.execute(
            "INSERT OR IGNORE INTO conta (id, nome, tipo, saldo_inicial, criado_em, atualizado_em) "
            "VALUES (?, 'Carteira', 'dinheiro', 0, ?, ?)",
            (id_fixo("conta", "Carteira"), PADRAO, PADRAO),
        )
        _envelhecer_padroes(con)
