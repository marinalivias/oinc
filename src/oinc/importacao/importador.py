import calendar
import re
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta

from oinc.erros import ErroValidacao
from oinc.importacao.leitores import Transacao
from oinc.modelos import Cofrinho, Movimentacao, MovimentoCofrinho
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.cofrinhos import RepositorioCofrinhos, RepositorioMovimentosCofrinho
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.servicos.cartao import datas_fatura
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.util import MESES, agora, somar_meses

REGRAS = [
    (("ifood", "99 food", "food ltda", "rappi", "delivery"), "Delivery"),
    (("drogasil", "droga", "farmacia", "farmácia", "pague menos", "drogaria"), "Farmácia"),
    (("enel", "sabesp", "energia", "agua", "água", "luz"), "Contas da casa"),
    (("claro", "vivo", "tim ", "oi ", "internet", "net servicos"), "Contas da casa"),
    (("posto", "combustivel", "combustível", "shell", "ipiranga", "petrobras", "diesel"), "Combustível"),
    (("uber", "99 pop", "99app", "99 tecnologia", "cabify"), "Aplicativo"),
    (("detran", "vistoria", "ipva", "licenciamento"), "Documentos e taxas"),
    (("spotify", "netflix", "prime video", "disney", "youtube", "deezer", "hbo", "max "), "Assinaturas"),
    (("riachuelo", "renner", "c&a", "cea ", "sapato", "calcado", "calçado", "shein", "zara"), "Roupas"),
    (("amazon", "mercado livre", "mercadolivre", "shopee", "magalu", "aliexpress"), "Compras"),
    (("claude", "anthropic", "openai", "chatgpt", "google one", "icloud", "apple.com"), "Assinaturas"),
    (("shopee",), "Compras"),
    (("restaurante", "pastel", "subway", "sanduich", "lanche", "burger", "pizza", "cafe", "café"), "Restaurante"),
    (("panificadora", "padaria", "supermercado", "mercado", "atacad", "assai", "assaí", "hortifruti", "acougue", "açougue"), "Mercado"),
    (("faculdade", "universidade", "mensalidade", "escola"), "Faculdade"),
]

PREFIXOS = [
    "Pagamento com Pix",
    "Pagamento de fatura",
    "Pagamento",
    "Pix enviado",
    "Pix recebido",
    "Transferência enviada pelo Pix",
    "Transferência recebida pelo Pix",
    "Transferência enviada",
    "Transferência Recebida",
    "Transferência recebida",
    "Compra no débito",
    "Compra no crédito",
]

SUFIXOS_EMPRESA = re.compile(
    r"\b(ltda\.?|s\.?a\.?|me|eireli|epp|instituicao de pagamento|agencia de restaurantes online|comercio e servicos.*|"
    r"servicos de varejo do brasil|distribuidora de energia)\b.*$",
    re.IGNORECASE,
)


@dataclass
class Item:
    transacao: Transacao
    acao: str
    descricao: str
    conta_id: str
    categoria_id: str | None = None
    conta_destino_id: str | None = None
    cofrinho: str | None = None
    metodo: str | None = None
    fixa_id: str | None = None
    parcela_numero: int | None = None
    parcela_total: int | None = None
    grupo: str | None = None
    revisar: bool = False
    prevista: bool = False
    registrado_id: str | None = None
    acao_original: str | None = None
    transferir: tuple[str, str] | None = None
    par: "Item | None" = field(default=None, repr=False)

    @property
    def valor(self) -> int:
        return abs(self.transacao.valor)


def limpar(transacao: Transacao) -> str:
    base = transacao.detalhe or transacao.descricao
    if not transacao.detalhe:
        for prefixo in PREFIXOS:
            if base.lower().startswith(prefixo.lower()):
                base = base[len(prefixo):]
                break
    if transacao.descricao == "Pagamento de fatura":
        return "Fatura do cartão"
    if transacao.banco == "nubank_cartao":
        texto = re.sub(r'^(Estorno de|Crédito de|IOF de) "(.*)"$', lambda m: f"{m.group(1)} {limpar_nome(m.group(2))}", transacao.descricao)
        return texto if texto != transacao.descricao else limpar_nome(transacao.descricao)
    base = re.sub(r"\bDL\*|\bMp\*", "", base, flags=re.IGNORECASE)
    base = re.sub(r"^\d{5,}\s+", "", base.strip())
    base = SUFIXOS_EMPRESA.sub("", base)
    base = re.sub(r"\s+\d{3,}$", "", base)
    base = " ".join(base.split()).strip(" -.,")
    if not base:
        base = transacao.descricao
    if base.isupper() or base.islower():
        base = " ".join(p.capitalize() if len(p) > 2 else p.lower() for p in base.split())
    return base[:60]


def limpar_nome(nome: str) -> str:
    nome = re.sub(r"^(Mp|Pg|Pag|Ec|Dl)\s*\*\s*", "", nome, flags=re.IGNORECASE)
    nome = " ".join(nome.replace("*", " ").split())
    if nome.isupper() or nome.islower():
        nome = " ".join(p.capitalize() if len(p) > 2 else p.lower() for p in nome.split())
    return nome[:60]


def metodo_de(transacao: Transacao) -> str | None:
    if transacao.banco == "nubank_cartao":
        return "credito"
    texto = transacao.descricao.lower()
    if "pix" in texto:
        return "pix"
    if "débito" in texto or "debito" in texto:
        return "debito"
    if "crédito" in texto or "credito" in texto:
        return "credito"
    return None


class Importador:
    def __init__(self, con: sqlite3.Connection, contas: dict[str, str]):
        self.con = con
        self.contas = contas
        self.categorias = RepositorioCategorias(con)
        self.movs = RepositorioMovimentacoes(con)
        self.por_nome = {}
        for c in self.categorias.listar():
            self.por_nome.setdefault(c.nome.lower(), c)

    def categoria(self, nome: str, tipo: str):
        c = self.por_nome.get(nome.lower())
        return c.id if c and c.tipo == tipo else None

    def ja_importada(self, origem_id: str) -> bool:
        for tabela in ("movimentacao", "cofrinho_movimento"):
            if self.con.execute(
                f"SELECT 1 FROM {tabela} WHERE excluido = 0 AND (origem_id = ? OR origem_id LIKE ? OR origem_id LIKE ?) LIMIT 1",
                (origem_id, f"{origem_id}+%", f"%+{origem_id}"),
            ).fetchone():
                return True
        return False

    def classificar(self, descricao: str, transacao: Transacao, tipo: str) -> tuple[str | None, bool]:
        sugestao = self.movs.sugestao(descricao)
        if sugestao and sugestao["tipo"] == tipo and sugestao["categoria_id"]:
            return sugestao["categoria_id"], False
        texto = f"{transacao.descricao} {transacao.detalhe}".lower() + " "
        if tipo == "despesa":
            if transacao.descricao == "Pagamento de fatura":
                return self.categoria("Fatura do cartão", "despesa") or self.categoria("Outros gastos", "despesa"), False
            for palavras, nome in REGRAS:
                if any(p in texto for p in palavras):
                    achada = self.categoria(nome, "despesa")
                    if achada:
                        return achada, False
            return self.categoria("Outros gastos", "despesa"), True
        if "rendimento" in texto:
            return self.categoria("Rendimentos", "receita"), False
        return self.categoria("Outras entradas", "receita"), True

    def preparar(self, transacoes: list[Transacao]) -> list[Item]:
        transacoes = list({t.origem_id: t for t in transacoes}.values())
        itens: list[Item] = []
        rendimentos: dict[tuple[str, str], list[Transacao]] = {}
        for t in transacoes:
            conta_id = self.contas[t.banco]
            texto = t.descricao.lower()
            reserva = re.match(r"dinheiro (reservado|retirado) (.+)", t.descricao, re.IGNORECASE)
            if t.descricao == "Pagamento de fatura" and "nubank_cartao" in self.contas:
                itens.append(
                    Item(
                        t,
                        "transferencia",
                        "Pagamento da fatura do cartão",
                        conta_id,
                        conta_destino_id=self.contas["nubank_cartao"],
                    )
                )
            elif reserva:
                itens.append(Item(t, "cofrinho", reserva.group(2).strip(), conta_id, cofrinho=reserva.group(2).strip()))
            elif texto.strip().endswith("rendimentos") or texto == "rendimentos":
                rendimentos.setdefault((t.banco, t.data.strftime("%Y-%m")), []).append(t)
            else:
                tipo = "receita" if t.valor > 0 else "despesa"
                descricao = limpar(t)
                categoria, revisar = self.classificar(descricao, t, tipo)
                item = Item(t, tipo, descricao, conta_id, categoria_id=categoria, metodo=metodo_de(t), revisar=revisar)
                if t.banco == "nubank_cartao" and "/" in t.detalhe:
                    numero, total = map(int, t.detalhe.split("/"))
                    item.parcela_numero, item.parcela_total = numero, total
                    item.grupo = t.origem_id.rsplit("|", 1)[0]
                    item.descricao = descricao
                    itens += self.parcelas_futuras(item)
                if tipo == "receita" and t.banco == "nubank_cartao":
                    item.categoria_id = self.categoria("Estornos", "receita") or item.categoria_id
                    item.revisar = False
                itens.append(item)
        for (banco, mes), lista in rendimentos.items():
            ano, numero = map(int, mes.split("-"))
            total = sum(x.valor for x in lista)
            if total <= 0:
                continue
            ultimo = max(x.data for x in lista)
            agregado = Transacao(banco, ultimo, "Rendimentos", total, f"{banco}|rendimentos|{mes}")
            itens.append(
                Item(
                    agregado,
                    "receita",
                    f"Rendimentos de {MESES[numero - 1].lower()}",
                    self.contas[banco],
                    categoria_id=self.categoria("Rendimentos", "receita"),
                )
            )
        unicos: dict[str, Item] = {}
        for item in itens:
            atual = unicos.get(item.transacao.origem_id)
            if atual is None or (atual.prevista and not item.prevista):
                unicos[item.transacao.origem_id] = item
        itens = list(unicos.values())
        self.herdar_categoria_iof(itens)
        self.parear_transferencias(itens)
        self.ligar_fixas(itens)
        for item in itens:
            if self.ja_importada(item.transacao.origem_id):
                if item.grupo and not item.prevista:
                    item.acao = "atualizar"
                    continue
                item.acao = "duplicado"
                if item.par and item.par.acao == "par":
                    item.par.acao = "duplicado"
        self.marcar_registrados(itens)
        self.parear_com_registrados(itens)
        return sorted(itens, key=lambda i: (i.transacao.data, i.transacao.origem_id))

    def marcar_registrados(self, itens: list[Item]) -> None:
        usados: set[str] = set()
        for item in itens:
            if item.acao not in ("despesa", "receita", "transferencia") or item.prevista:
                continue
            t = item.transacao
            filtro, parametros = "AND conta_id = ?", [item.conta_id]
            if item.acao == "transferencia":
                filtro, parametros = "AND conta_id = ? AND conta_destino_id = ?", [item.conta_id, item.conta_destino_id]
            linhas = self.con.execute(
                f"""SELECT id FROM movimentacao
                    WHERE excluido = 0 AND origem_id IS NULL AND tipo = ? AND valor = ? AND data BETWEEN ? AND ? {filtro}
                    ORDER BY abs(julianday(data) - julianday(?))""",
                [
                    item.acao,
                    item.valor,
                    (t.data - timedelta(days=3)).isoformat(),
                    (t.data + timedelta(days=3)).isoformat(),
                    *parametros,
                    t.data.isoformat(),
                ],
            ).fetchall()
            livre = next((l[0] for l in linhas if l[0] not in usados), None)
            if livre:
                usados.add(livre)
                item.acao_original, item.acao, item.registrado_id = item.acao, "registrado", livre

    def parear_com_registrados(self, itens: list[Item]) -> None:
        cartoes = {c.id for c in RepositorioContas(self.con).cartoes()}
        usados: set[str] = set()
        for item in itens:
            if item.acao not in ("despesa", "receita") or item.prevista or item.conta_id in cartoes:
                continue
            outro = "receita" if item.acao == "despesa" else "despesa"
            t = item.transacao
            linhas = self.con.execute(
                """SELECT id, conta_id, origem_id FROM movimentacao
                    WHERE excluido = 0 AND tipo = ? AND valor = ? AND conta_id != ? AND origem_id IS NOT NULL
                      AND data BETWEEN ? AND ? AND lower(trim(descricao)) = lower(trim(?))""",
                (
                    outro,
                    item.valor,
                    item.conta_id,
                    (t.data - timedelta(days=1)).isoformat(),
                    (t.data + timedelta(days=1)).isoformat(),
                    item.descricao,
                ),
            ).fetchall()
            for id_, conta_id, _ in linhas:
                if id_ in usados or conta_id in cartoes:
                    continue
                usados.add(id_)
                saida, entrada = (item.conta_id, conta_id) if item.acao == "despesa" else (conta_id, item.conta_id)
                item.acao_original, item.acao, item.registrado_id, item.transferir = item.acao, "converter", id_, (saida, entrada)
                item.revisar = False
                break

    def parcelas_futuras(self, item: Item) -> list[Item]:
        futuras = []
        t = item.transacao
        cartao = RepositorioContas(self.con).obter(item.conta_id)
        ano1, mes1 = map(int, item.grupo.rsplit("|", 1)[1].split("-"))
        for numero in range(item.parcela_numero + 1, item.parcela_total + 1):
            if cartao and cartao.dia_fechamento:
                inicio, _, _ = datas_fatura(cartao, *somar_meses(ano1, mes1, numero - 1))
                ano, mes, dia = inicio.year, inicio.month, inicio.day
            else:
                ano, mes = somar_meses(t.data.year, t.data.month, numero - item.parcela_numero)
                dia = min(t.data.day, calendar.monthrange(ano, mes)[1])
            fa, fm = somar_meses(ano1, mes1, numero - 1)
            futura = Transacao(
                t.banco, date(ano, mes, dia), t.descricao, t.valor, f"{item.grupo}|{numero}", f"{numero}/{item.parcela_total}", f"{fa}-{fm:02d}"
            )
            futuras.append(
                Item(
                    futura,
                    item.acao,
                    item.descricao,
                    item.conta_id,
                    categoria_id=item.categoria_id,
                    metodo="credito",
                    parcela_numero=numero,
                    parcela_total=item.parcela_total,
                    grupo=item.grupo,
                    revisar=False,
                    prevista=True,
                )
            )
        return futuras

    def herdar_categoria_iof(self, itens: list[Item]) -> None:
        por_nome = {i.descricao: i for i in itens if i.transacao.banco == "nubank_cartao" and i.acao == "despesa"}
        for i in itens:
            if i.descricao.startswith("IOF de "):
                original = por_nome.get(i.descricao[7:])
                if original and original.categoria_id:
                    i.categoria_id = original.categoria_id
                    i.revisar = False

    def parear_transferencias(self, itens: list[Item]) -> None:
        saidas = [i for i in itens if i.acao == "despesa" and i.transacao.banco != "nubank_cartao"]
        entradas = [i for i in itens if i.acao == "receita" and i.transacao.banco != "nubank_cartao"]
        for saida in saidas:
            for entrada in entradas:
                if (
                    entrada.par is None
                    and entrada.conta_id != saida.conta_id
                    and entrada.transacao.valor == -saida.transacao.valor
                    and abs((entrada.transacao.data - saida.transacao.data).days) <= 1
                ):
                    saida.acao = "transferencia"
                    saida.conta_destino_id = entrada.conta_id
                    saida.categoria_id = None
                    saida.revisar = False
                    saida.descricao = "Transferência entre contas"
                    entrada.acao = "par"
                    entrada.revisar = False
                    entrada.par = saida
                    saida.par = entrada
                    break

    def ligar_fixas(self, itens: list[Item]) -> None:
        repo = RepositorioContasFixas(self.con)
        usados: set[tuple[str, str]] = set()
        for item in itens:
            if item.acao != "despesa" or not item.categoria_id:
                continue
            ano, mes = item.transacao.data.year, item.transacao.data.month
            for fixa in repo.ativas(ano, mes):
                chave = (fixa.id, f"{ano}-{mes}")
                if chave in usados or repo.pagamento(fixa.id, ano, mes):
                    continue
                mesma_categoria = fixa.categoria_id == item.categoria_id
                perto = abs(item.valor - fixa.valor) <= max(fixa.valor * (0.25 if fixa.valor_variavel else 0.05), 100)
                exato = not fixa.valor_variavel and item.valor == fixa.valor and item.conta_id == fixa.conta_id
                if (mesma_categoria and perto) or exato:
                    item.fixa_id = fixa.id
                    item.descricao = fixa.descricao
                    item.categoria_id = fixa.categoria_id
                    item.revisar = False
                    usados.add(chave)
                    break

    def aplicar(self, itens: list[Item]) -> dict[str, int]:
        contagem = {"lancamentos": 0, "transferencias": 0, "cofrinhos": 0, "ignorados": 0}
        cofrinhos = RepositorioCofrinhos(self.con)
        movs_cofrinho = RepositorioMovimentosCofrinho(self.con)
        existentes = {c.nome.lower(): c for c in cofrinhos.listar()}
        for item in itens:
            t = item.transacao
            if item.acao == "atualizar":
                with self.con:
                    self.con.execute(
                        "UPDATE movimentacao SET valor = ?, data = ?, fatura = ? WHERE origem_id = ? AND excluido = 0",
                        (item.valor, t.data.isoformat(), t.fatura or None, t.origem_id),
                    )
                continue
            if item.acao == "converter":
                saida, entrada = item.transferir
                with self.con:
                    self.con.execute(
                        """UPDATE movimentacao SET tipo = 'transferencia', conta_id = ?, conta_destino_id = ?, categoria_id = NULL,
                               metodo = NULL, descricao = 'Transferência entre contas', origem_id = origem_id || '+' || ?, atualizado_em = ?
                           WHERE id = ?""",
                        (saida, entrada, t.origem_id, agora(), item.registrado_id),
                    )
                contagem["transferencias"] += 1
                continue
            if item.acao == "registrado":
                origem = f"{t.origem_id}+{item.par.transacao.origem_id}" if item.par else t.origem_id
                with self.con:
                    self.con.execute(
                        "UPDATE movimentacao SET origem_id = ?, atualizado_em = ? WHERE id = ? AND origem_id IS NULL",
                        (origem, agora(), item.registrado_id),
                    )
                contagem["ignorados"] += 1
                continue
            if item.acao in ("duplicado", "par", "ignorar"):
                contagem["ignorados"] += item.acao != "par"
                continue
            if item.acao == "cofrinho":
                cofrinho = existentes.get(item.cofrinho.lower())
                if cofrinho is None:
                    cofrinho = cofrinhos.salvar(Cofrinho(nome=item.cofrinho, meta=100000))
                    existentes[item.cofrinho.lower()] = cofrinho
                movs_cofrinho.salvar(
                    MovimentoCofrinho(
                        cofrinho_id=cofrinho.id,
                        conta_id=item.conta_id,
                        valor=-t.valor,
                        data=t.data.isoformat(),
                        origem_id=t.origem_id,
                    )
                )
                contagem["cofrinhos"] += 1
                continue
            mov = Movimentacao(
                tipo=item.acao,
                valor=item.valor,
                data=t.data.isoformat(),
                conta_id=item.conta_id,
                descricao=item.descricao,
                categoria_id=item.categoria_id if item.acao != "transferencia" else None,
                conta_destino_id=item.conta_destino_id,
                metodo=None if item.acao == "transferencia" else item.metodo,
                fixa_id=item.fixa_id,
                origem_id=f"{t.origem_id}+{item.par.transacao.origem_id}" if item.par else t.origem_id,
                grupo_id=str(uuid.uuid5(uuid.NAMESPACE_URL, item.grupo)) if item.grupo else None,
                parcela_numero=item.parcela_numero,
                parcela_total=item.parcela_total,
                fatura=t.fatura or None,
            )
            try:
                self.movs.salvar(mov)
            except ErroValidacao:
                mov.categoria_id = self.categoria("Outros gastos" if item.acao == "despesa" else "Outras entradas", item.acao)
                self.movs.salvar(mov)
            if item.acao == "transferencia":
                contagem["transferencias"] += 1
            else:
                contagem["lancamentos"] += 1
        return contagem


def saldo_minimo_cofrinhos(con: sqlite3.Connection, ate: date | None = None) -> dict[str, int]:
    resultado = {}
    for c in RepositorioCofrinhos(con).listar():
        saldo = menor = 0
        for m in sorted(RepositorioMovimentosCofrinho(con).do_cofrinho(c.id), key=lambda x: x.data):
            saldo += m.valor
            menor = min(menor, saldo)
        resultado[c.id] = -menor
    return resultado
