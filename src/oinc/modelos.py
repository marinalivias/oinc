from dataclasses import dataclass, field

from oinc.util import novo_id

TIPOS_CONTA = {
    "corrente": "Conta corrente",
    "poupanca": "Poupança",
    "dinheiro": "Dinheiro",
    "cartao": "Cartão de crédito",
    "investimento": "Investimento",
}

TIPOS_MOVIMENTACAO = {
    "despesa": "Despesa",
    "receita": "Receita",
    "transferencia": "Transferência",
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
    cor: str = "#A8A0A6"
    icone: str = "sell_rounded"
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
