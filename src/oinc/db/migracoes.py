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
    """
    ALTER TABLE movimentacao ADD COLUMN metodo TEXT;
    ALTER TABLE movimentacao ADD COLUMN grupo_id TEXT;
    ALTER TABLE movimentacao ADD COLUMN parcela_numero INTEGER;
    ALTER TABLE movimentacao ADD COLUMN parcela_total INTEGER;
    ALTER TABLE movimentacao ADD COLUMN fixa_id TEXT;
    ALTER TABLE categoria ADD COLUMN limite INTEGER;

    CREATE INDEX idx_movimentacao_grupo ON movimentacao (grupo_id);
    CREATE INDEX idx_movimentacao_fixa ON movimentacao (fixa_id);
    CREATE INDEX idx_movimentacao_descricao ON movimentacao (descricao);

    CREATE TABLE conta_fixa (
        id TEXT PRIMARY KEY,
        descricao TEXT NOT NULL,
        valor INTEGER NOT NULL CHECK (valor > 0),
        dia INTEGER NOT NULL CHECK (dia BETWEEN 1 AND 31),
        categoria_id TEXT NOT NULL REFERENCES categoria (id),
        conta_id TEXT NOT NULL REFERENCES conta (id),
        metodo TEXT,
        ativa INTEGER NOT NULL DEFAULT 1,
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL,
        excluido INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE cofrinho (
        id TEXT PRIMARY KEY,
        nome TEXT NOT NULL,
        meta INTEGER NOT NULL CHECK (meta > 0),
        prazo TEXT,
        cor TEXT NOT NULL DEFAULT '#F2C14E',
        icone TEXT NOT NULL DEFAULT 'savings_rounded',
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL,
        excluido INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE cofrinho_movimento (
        id TEXT PRIMARY KEY,
        cofrinho_id TEXT NOT NULL REFERENCES cofrinho (id),
        conta_id TEXT NOT NULL REFERENCES conta (id),
        valor INTEGER NOT NULL CHECK (valor <> 0),
        data TEXT NOT NULL,
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL,
        excluido INTEGER NOT NULL DEFAULT 0
    );

    CREATE INDEX idx_cofrinho_movimento_data ON cofrinho_movimento (data);
    """,
    """
    ALTER TABLE movimentacao ADD COLUMN origem_id TEXT;
    ALTER TABLE cofrinho_movimento ADD COLUMN origem_id TEXT;
    ALTER TABLE conta_fixa ADD COLUMN parcela_total INTEGER;
    ALTER TABLE conta_fixa ADD COLUMN inicio TEXT;
    ALTER TABLE conta_fixa ADD COLUMN dia_flexivel INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE conta_fixa ADD COLUMN valor_variavel INTEGER NOT NULL DEFAULT 0;
    CREATE INDEX idx_movimentacao_origem ON movimentacao (origem_id);
    CREATE INDEX idx_cofrinho_movimento_origem ON cofrinho_movimento (origem_id);
    """,
    """
    ALTER TABLE conta ADD COLUMN dia_fechamento INTEGER;
    ALTER TABLE conta ADD COLUMN dia_vencimento INTEGER;
    ALTER TABLE conta ADD COLUMN limite INTEGER;
    """,
    """
    ALTER TABLE movimentacao ADD COLUMN fatura TEXT;
    CREATE INDEX idx_movimentacao_fatura ON movimentacao (conta_id, fatura);
    """,
    """
    ALTER TABLE cofrinho ADD COLUMN contar_no_saldo INTEGER NOT NULL DEFAULT 0;
    """,
    """
    ALTER TABLE cofrinho_movimento ADD COLUMN afeta_conta INTEGER NOT NULL DEFAULT 1;
    """,
    """
    ALTER TABLE conta ADD COLUMN cor TEXT;
    """,
    """
    ALTER TABLE conta_fixa ADD COLUMN reajuste_valor INTEGER;
    ALTER TABLE conta_fixa ADD COLUMN reajuste_inicio TEXT;

    CREATE TABLE plano (
        id TEXT PRIMARY KEY,
        tipo TEXT NOT NULL CHECK (tipo IN ('meta', 'cenario')),
        nome TEXT NOT NULL,
        dados TEXT NOT NULL DEFAULT '{}',
        criado_em TEXT NOT NULL,
        atualizado_em TEXT NOT NULL,
        excluido INTEGER NOT NULL DEFAULT 0
    );
    """,
    """
    ALTER TABLE conta ADD COLUMN rendimento REAL;
    """,
    """
    ALTER TABLE cofrinho ADD COLUMN rendimento REAL;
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
