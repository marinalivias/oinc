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
    "despesa": "Gasto",
    "receita": "Entrada",
    "transferencia": "Transferência",
}


@dataclass
class Conta:
    nome: str
    tipo: str = "corrente"
    saldo_inicial: int = 0
    dia_fechamento: int | None = None
    dia_vencimento: int | None = None
    limite: int | None = None
    cor: str | None = None
    rendimento: float | None = None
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
    origem_id: str | None = None
    fatura: str | None = None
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
    parcela_total: int | None = None
    inicio: str | None = None
    dia_flexivel: int = 0
    valor_variavel: int = 0
    reajuste_valor: int | None = None
    reajuste_inicio: str | None = None
    id: str = field(default_factory=novo_id)

    def reajustada(self, ano: int, mes: int) -> bool:
        if not self.reajuste_valor or not self.reajuste_inicio:
            return False
        a, m = map(int, self.reajuste_inicio.split("-")[:2])
        return (ano, mes) >= (a, m)

    def parcela(self, ano: int, mes: int) -> int | None:
        if not self.parcela_total or not self.inicio:
            return None
        a, m = map(int, self.inicio.split("-")[:2])
        return (ano - a) * 12 + (mes - m) + 1

    def vale_no_mes(self, ano: int, mes: int) -> bool:
        numero = self.parcela(ano, mes)
        return numero is None or 1 <= numero <= self.parcela_total


@dataclass
class Plano:
    tipo: str
    nome: str
    dados: str = "{}"
    id: str = field(default_factory=novo_id)


@dataclass
class Cofrinho:
    nome: str
    meta: int
    prazo: str | None = None
    cor: str = "#F2C14E"
    icone: str = "savings_rounded"
    contar_no_saldo: int = 0
    rendimento: float | None = None
    id: str = field(default_factory=novo_id)


@dataclass
class MovimentoCofrinho:
    cofrinho_id: str
    conta_id: str
    valor: int
    data: str
    origem_id: str | None = None
    afeta_conta: int = 1
    id: str = field(default_factory=novo_id)
