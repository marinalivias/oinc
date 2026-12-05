from dataclasses import dataclass, field

from financas.util import novo_id

TIPOS_CONTA = {
    "corrente": "Conta corrente",
    "poupanca": "Poupanca",
    "dinheiro": "Dinheiro",
    "cartao": "Cartao de credito",
    "investimento": "Investimento",
}

TIPOS_MOVIMENTACAO = {
    "despesa": "Despesa",
    "receita": "Receita",
    "transferencia": "Transferencia",
}


@dataclass
class Conta:
    nome: str
    tipo: str = "corrente"
    saldo_inicial: int = 0
    id: str = field(default_factory=novo_id)


@dataclass
class Categoria:
    nome: str
    tipo: str = "despesa"
    pai_id: str | None = None
    cor: str = "#607D8B"
    id: str = field(default_factory=novo_id)


@dataclass
class Movimentacao:
    tipo: str
    valor: int
    data: str
    conta_id: str
    descricao: str = ""
    categoria_id: str | None = None
    conta_destino_id: str | None = None
    id: str = field(default_factory=novo_id)
