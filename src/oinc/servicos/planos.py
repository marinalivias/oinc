import json
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import date

from oinc.erros import ErroValidacao
from oinc.modelos import Plano
from oinc.repositorios.base import Repositorio
from oinc.servicos.previsao import Ajuste, MesPrevisto, projetar
from oinc.servicos.saldo import totais_categorias
from oinc.util import MESES, intervalo_mes, somar_meses


class RepositorioPlanos(Repositorio[Plano]):
    tabela = "plano"
    modelo = Plano
    ordem = "criado_em"

    def validar(self, plano: Plano) -> None:
        plano.nome = plano.nome.strip()
        if not plano.nome:
            raise ErroValidacao("Dê um nome")
        if plano.tipo not in ("meta", "cenario"):
            raise ErroValidacao("Tipo inválido")

    def do_tipo(self, tipo: str) -> list[Plano]:
        return [p for p in self.listar() if p.tipo == tipo]


@dataclass
class Meta:
    nome: str
    valor: int
    ano: int
    mes: int
    id: str | None = None


@dataclass
class Cenario:
    nome: str
    ajustes: list[Ajuste] = field(default_factory=list)
    id: str | None = None


def metas(con: sqlite3.Connection) -> list[Meta]:
    lista = []
    for p in RepositorioPlanos(con).do_tipo("meta"):
        dados = json.loads(p.dados or "{}")
        lista.append(Meta(p.nome, int(dados.get("valor", 0)), int(dados.get("ano", 0)), int(dados.get("mes", 1)), p.id))
    return lista


def salvar_meta(con: sqlite3.Connection, meta: Meta) -> Meta:
    if meta.valor <= 0:
        raise ErroValidacao("O valor da meta precisa ser maior que zero")
    hoje = date.today()
    if (meta.ano, meta.mes) < (hoje.year, hoje.month):
        raise ErroValidacao("Escolha um mês daqui para frente")
    plano = Plano("meta", meta.nome, json.dumps({"valor": meta.valor, "ano": meta.ano, "mes": meta.mes}))
    if meta.id:
        plano.id = meta.id
    meta.id = RepositorioPlanos(con).salvar(plano).id
    return meta


def cenarios(con: sqlite3.Connection) -> list[Cenario]:
    lista = []
    for p in RepositorioPlanos(con).do_tipo("cenario"):
        dados = json.loads(p.dados or "{}")
        lista.append(Cenario(p.nome, [Ajuste(**a) for a in dados.get("ajustes", [])], p.id))
    return lista


def salvar_cenario(con: sqlite3.Connection, cenario: Cenario) -> Cenario:
    plano = Plano("cenario", cenario.nome, json.dumps({"ajustes": [asdict(a) for a in cenario.ajustes]}))
    if cenario.id:
        plano.id = cenario.id
    cenario.id = RepositorioPlanos(con).salvar(plano).id
    return cenario


def excluir_plano(con: sqlite3.Connection, plano_id: str) -> None:
    RepositorioPlanos(con).excluir(plano_id)


@dataclass
class SituacaoMeta:
    meta: Meta
    previsto: int | None
    hoje: int
    meses: int

    @property
    def falta(self) -> int:
        return max(self.meta.valor - (self.previsto or 0), 0)

    @property
    def por_mes(self) -> int:
        return -(-self.falta // max(self.meses, 1))

    @property
    def chega(self) -> bool:
        return self.previsto is not None and self.previsto >= self.meta.valor

    @property
    def progresso(self) -> float:
        return max(0.0, min(self.hoje / self.meta.valor, 1.0)) if self.meta.valor else 0.0


def avaliar_meta(meta: Meta, previstos: list[MesPrevisto]) -> SituacaoMeta:
    hoje = previstos[0].inicio if previstos else 0
    alvo = next((m for m in previstos if (m.ano, m.mes) == (meta.ano, meta.mes)), None)
    meses = sum(1 for m in previstos if (m.ano, m.mes) <= (meta.ano, meta.mes))
    return SituacaoMeta(meta, alvo.saldo if alvo else None, hoje, meses)


def meses_ate(ano: int, mes: int, hoje: date | None = None) -> int:
    hoje = hoje or date.today()
    return (ano - hoje.year) * 12 + (mes - hoje.month)


@dataclass
class Resposta:
    agora_ok: bool
    menor_saldo: int
    mes_menor: str
    melhor_inicio: int | None


def posso_comprar(con: sqlite3.Connection, valor: int, parcelas: int = 1, hoje: date | None = None, **opcoes) -> Resposta:
    parcelas = max(parcelas, 1)
    horizonte = max(6, parcelas + 1)

    def menor(inicio: int) -> MesPrevisto:
        tipo = "gasto" if parcelas == 1 else "parcelado"
        previstos = projetar(con, horizonte + inicio, [Ajuste(tipo, valor, mes=inicio, parcelas=parcelas)], hoje, **opcoes)
        return min(previstos, key=lambda m: m.saldo)

    agora = menor(0)
    melhor = None
    if agora.saldo < 0:
        for inicio in range(1, 7):
            if menor(inicio).saldo >= 0:
                melhor = inicio
                break
    return Resposta(agora.saldo >= 0, agora.saldo, f"{MESES[agora.mes - 1].lower()} de {agora.ano}", melhor)


def nome_mes_futuro(indice: int, hoje: date | None = None) -> str:
    hoje = hoje or date.today()
    ano, mes = somar_meses(hoje.year, hoje.month, indice)
    return f"{MESES[mes - 1].lower()} de {ano}"


@dataclass
class ItemOrcamento:
    categoria_id: str
    nome: str
    cor: str
    icone: str
    limite: int | None
    gasto: int
    media: int

    @property
    def parte(self) -> float:
        return self.gasto / self.limite if self.limite else 0.0


def orcamento_mes(con: sqlite3.Connection, ano: int, mes: int) -> list[ItemOrcamento]:
    from oinc.repositorios.categorias import RepositorioCategorias

    totais = totais_categorias(con, *intervalo_mes(ano, mes))
    anteriores = [totais_categorias(con, *intervalo_mes(*somar_meses(ano, mes, -i))) for i in range(1, 4)]
    itens = []
    for pai, filhas in RepositorioCategorias(con).em_arvore("despesa"):
        ids = [pai.id] + [f.id for f in filhas]
        gasto = sum(totais.get(i, (0, 0))[0] for i in ids)
        historico = [sum(t.get(i, (0, 0))[0] for i in ids) for t in anteriores]
        usados = [h for h in historico if h]
        media = sum(usados) // len(usados) if usados else 0
        if pai.limite or gasto or media:
            itens.append(ItemOrcamento(pai.id, pai.nome, pai.cor, pai.icone, pai.limite, gasto, media))
    return sorted(itens, key=lambda i: (i.limite is None, -i.parte, -i.gasto))
