import json
import sqlite3
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from oinc.db.migracoes import versao
from oinc.util import agora

FORMATO = 1

CADASTROS = ["conta", "categoria", "cofrinho", "conta_fixa", "plano"]
REGISTROS = ["movimentacao", "cofrinho_movimento"]
ORDEM = CADASTROS + REGISTROS

NOMES = {
    "conta": "contas",
    "categoria": "categorias",
    "cofrinho": "cofrinhos",
    "conta_fixa": "contas fixas",
    "plano": "metas e cenários",
    "movimentacao": "lançamentos",
    "cofrinho_movimento": "movimentos de cofrinho",
}

REFERENCIAS = {
    "categoria": {"pai_id": "categoria"},
    "conta_fixa": {"categoria_id": "categoria", "conta_id": "conta"},
    "movimentacao": {
        "conta_id": "conta",
        "conta_destino_id": "conta",
        "categoria_id": "categoria",
        "fixa_id": "conta_fixa",
    },
    "cofrinho_movimento": {"cofrinho_id": "cofrinho", "conta_id": "conta"},
}


class ErroTroca(ValueError):
    pass


@dataclass
class Resultado:
    novos: dict[str, int] = field(default_factory=dict)
    atualizados: dict[str, int] = field(default_factory=dict)
    iguais: int = 0

    def contar(self, onde: dict[str, int], tabela: str) -> None:
        onde[tabela] = onde.get(tabela, 0) + 1

    @property
    def total_novos(self) -> int:
        return sum(self.novos.values())

    @property
    def total_atualizados(self) -> int:
        return sum(self.atualizados.values())


def _colunas(con: sqlite3.Connection, tabela: str) -> list[str]:
    return [linha[1] for linha in con.execute(f"PRAGMA table_info({tabela})")]


def _linhas(con: sqlite3.Connection, sql: str, parametros=()) -> list[dict]:
    cursor = con.execute(sql, parametros)
    nomes = [c[0] for c in cursor.description]
    return [dict(zip(nomes, linha)) for linha in cursor.fetchall()]


def exportar(con: sqlite3.Connection, inicio: date | None = None, fim: date | None = None) -> dict:
    tabelas = {}
    for tabela in CADASTROS:
        tabelas[tabela] = _linhas(con, f"SELECT * FROM {tabela} ORDER BY criado_em")
    filtro, parametros = "", []
    if inicio:
        filtro += " AND data >= ?"
        parametros.append(inicio.isoformat())
    if fim:
        filtro += " AND data <= ?"
        parametros.append(fim.isoformat())
    for tabela in REGISTROS:
        tabelas[tabela] = _linhas(con, f"SELECT * FROM {tabela} WHERE 1 = 1{filtro} ORDER BY data, criado_em", parametros)
    return {
        "app": "oinc",
        "formato": FORMATO,
        "versao_banco": versao(con),
        "gerado_em": agora(),
        "periodo": {
            "inicio": inicio.isoformat() if inicio else None,
            "fim": fim.isoformat() if fim else None,
        },
        "tabelas": tabelas,
    }


def nome_arquivo(inicio: date | None, fim: date | None) -> str:
    if inicio and fim:
        return f"oinc-{inicio.isoformat()}-a-{fim.isoformat()}.json"
    if inicio:
        return f"oinc-desde-{inicio.isoformat()}.json"
    if fim:
        return f"oinc-ate-{fim.isoformat()}.json"
    return f"oinc-tudo-{date.today().isoformat()}.json"


def para_bytes(dados: dict) -> bytes:
    return json.dumps(dados, ensure_ascii=False, indent=1).encode("utf-8")


def ler(conteudo: bytes | str | Path) -> dict:
    try:
        if isinstance(conteudo, Path):
            conteudo = conteudo.read_bytes()
        dados = json.loads(conteudo)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ErroTroca("Esse arquivo não é uma exportação do Oinc.")
    return validar(dados)


def validar(dados) -> dict:
    if not isinstance(dados, dict) or dados.get("app") != "oinc" or not isinstance(dados.get("tabelas"), dict):
        raise ErroTroca("Esse arquivo não é uma exportação do Oinc.")
    if dados.get("formato", 0) > FORMATO:
        raise ErroTroca("Esse arquivo veio de uma versão mais nova do Oinc. Atualize o app para importar.")
    return dados


def _chave_natural(tabela: str, linha: dict, ids: dict[str, dict[str, str]]):
    if tabela == "conta":
        return (linha.get("nome", "").strip().lower(), linha.get("tipo"))
    if tabela == "categoria":
        pai = linha.get("pai_id")
        pai = ids["categoria"].get(pai, pai)
        return (linha.get("nome", "").strip().lower(), linha.get("tipo"), pai)
    if tabela == "cofrinho":
        return (linha.get("nome", "").strip().lower(),)
    if tabela == "conta_fixa":
        return (linha.get("descricao", "").strip().lower(),)
    if tabela == "plano":
        return (linha.get("tipo"), linha.get("nome", "").strip().lower())
    return None


def _local_por_chave(con: sqlite3.Connection, tabela: str, chave, ids) -> str | None:
    if chave is None:
        return None
    for linha in _linhas(con, f"SELECT * FROM {tabela} WHERE excluido = 0"):
        if _chave_natural(tabela, linha, ids) == chave:
            return linha["id"]
    return None


def _local_por_origem(con: sqlite3.Connection, tabela: str, linha: dict, bloqueados: set[str]) -> str | None:
    if not linha.get("origem_id") or tabela != "movimentacao":
        return None
    for (candidato,) in con.execute(
        "SELECT id FROM movimentacao WHERE origem_id = ? AND tipo = ? AND valor = ? AND data = ? AND excluido = 0",
        (linha["origem_id"], linha.get("tipo"), linha.get("valor"), linha.get("data")),
    ):
        if candidato not in bloqueados:
            return candidato
    return None


def importar(con: sqlite3.Connection, dados: dict) -> Resultado:
    dados = validar(dados)
    resultado = Resultado()
    ids: dict[str, dict[str, str]] = {t: {} for t in ORDEM}
    with con:
        for tabela in ORDEM:
            colunas = set(_colunas(con, tabela))
            linhas = dados["tabelas"].get(tabela) or []
            if tabela == "categoria":
                linhas = sorted(linhas, key=lambda l: l.get("pai_id") is not None)
            bloqueados = {l["id"] for l in linhas if isinstance(l, dict) and l.get("id")}
            for original in linhas:
                if not isinstance(original, dict) or not original.get("id"):
                    continue
                linha = {k: v for k, v in original.items() if k in colunas}
                for coluna, alvo in REFERENCIAS.get(tabela, {}).items():
                    if linha.get(coluna):
                        linha[coluna] = ids[alvo].get(linha[coluna], linha[coluna])
                existente = con.execute(f"SELECT id, atualizado_em FROM {tabela} WHERE id = ?", (linha["id"],)).fetchone()
                if existente is None and not linha.get("excluido"):
                    local = _local_por_origem(con, tabela, linha, bloqueados) or _local_por_chave(
                        con, tabela, _chave_natural(tabela, linha, ids), ids
                    )
                    if local in bloqueados:
                        local = None
                    if local:
                        bloqueados.add(local)
                        ids[tabela][linha["id"]] = local
                        linha["id"] = local
                        existente = con.execute(
                            f"SELECT id, atualizado_em FROM {tabela} WHERE id = ?", (local,)
                        ).fetchone()
                if existente is None:
                    nomes = list(linha)
                    con.execute(
                        f"INSERT INTO {tabela} ({', '.join(nomes)}) VALUES ({', '.join('?' for _ in nomes)})",
                        [linha[n] for n in nomes],
                    )
                    resultado.contar(resultado.novos, tabela)
                elif (linha.get("atualizado_em") or "") > (existente[1] or ""):
                    nomes = [n for n in linha if n not in ("id", "criado_em")]
                    con.execute(
                        f"UPDATE {tabela} SET {', '.join(f'{n} = ?' for n in nomes)} WHERE id = ?",
                        [linha[n] for n in nomes] + [linha["id"]],
                    )
                    resultado.contar(resultado.atualizados, tabela)
                else:
                    resultado.iguais += 1
    return resultado


def resumo(resultado: Resultado) -> str:
    if not resultado.total_novos and not resultado.total_atualizados:
        return "Nada mudou: tudo o que está no arquivo já estava aqui."
    partes = []
    for tabela in ORDEM:
        novos = resultado.novos.get(tabela, 0)
        atualizados = resultado.atualizados.get(tabela, 0)
        if novos or atualizados:
            textos = []
            if novos:
                textos.append(f"{novos} {'novo' if novos == 1 else 'novos'}")
            if atualizados:
                textos.append(f"{atualizados} {'atualizado' if atualizados == 1 else 'atualizados'}")
            partes.append(f"{NOMES[tabela].capitalize()}: {' e '.join(textos)}")
    return "\n".join(partes)
