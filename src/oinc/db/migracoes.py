import sqlite3

MIGRACOES = [
    """
    CREATE TABLE conta (
        id TEXT PRIMARY KEY,
        nome TEXT NOT NULL,
        tipo TEXT NOT NULL CHECK (tipo IN ('corrente', 'poupanca', 'dinheiro', 'cartao', 'investimento')),
        saldo_inicial INTEGER NOT NULL DEFAULT 0,
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL,
        excluido INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE categoria (
        id TEXT PRIMARY KEY,
        nome TEXT NOT NULL,
        tipo TEXT NOT NULL CHECK (tipo IN ('receita', 'despesa')),
        pai_id TEXT REFERENCES categoria (id),
        cor TEXT NOT NULL DEFAULT '#607D8B',
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL,
        excluido INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE movimentacao (
        id TEXT PRIMARY KEY,
        tipo TEXT NOT NULL CHECK (tipo IN ('receita', 'despesa', 'transferencia')),
        valor INTEGER NOT NULL CHECK (valor > 0),
        data TEXT NOT NULL,
        descricao TEXT NOT NULL DEFAULT '',
        conta_id TEXT NOT NULL REFERENCES conta (id),
        conta_destino_id TEXT REFERENCES conta (id),
        categoria_id TEXT REFERENCES categoria (id),
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL,
        excluido INTEGER NOT NULL DEFAULT 0,
        CHECK (
            (tipo = 'transferencia' AND conta_destino_id IS NOT NULL AND conta_destino_id <> conta_id)
            OR (tipo <> 'transferencia' AND conta_destino_id IS NULL)
        )
    );

    CREATE INDEX idx_movimentacao_data ON movimentacao (data);
    CREATE INDEX idx_movimentacao_conta ON movimentacao (conta_id);
    CREATE INDEX idx_movimentacao_categoria ON movimentacao (categoria_id);
    """,
    """
    ALTER TABLE categoria ADD COLUMN icone TEXT NOT NULL DEFAULT 'sell_rounded';
    """,
]


def versao(con: sqlite3.Connection) -> int:
    return con.execute("PRAGMA user_version").fetchone()[0]


def migrar(con: sqlite3.Connection) -> None:
    atual = versao(con)
    for numero, sql in enumerate(MIGRACOES[atual:], start=atual + 1):
        with con:
            con.executescript(sql)
            con.execute(f"PRAGMA user_version = {numero}")
