from dataclasses import dataclass, field

from oinc.util import novo_id

TIPOS_CONTA = {
    "corrente": "Conta corrente",
    "poupanca": "Poupança",
    "dinheiro": "Dinheiro",
    "cartao": "Cartão de crédito",
    "investimento": "Investimento",
}

METODOS = {
    "pix": "Pix",
    "debito": "Débito",
    "credito": "Crédito",
    "dinheiro": "Dinheiro",
    "boleto": "Boleto",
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
    limite: int | None = None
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
    metodo: str | None = None
    grupo_id: str | None = None
    parcela_numero: int | None = None
    parcela_total: int | None = None
    fixa_id: str | None = None
    id: str = field(default_factory=novo_id)


@dataclass
class ContaFixa:
    descricao: str
    valor: int
    dia: int
    categoria_id: str
    conta_id: str
    metodo: str | None = None
    ativa: int = 1
    id: str = field(default_factory=novo_id)


@dataclass
class Cofrinho:
    nome: str
    meta: int
    prazo: str | None = None
    cor: str = "#F2C14E"
    icone: str = "savings_rounded"
    id: str = field(default_factory=novo_id)


@dataclass
class MovimentoCofrinho:
    cofrinho_id: str
    conta_id: str
    valor: int
    data: str
    id: str = field(default_factory=novo_id)
