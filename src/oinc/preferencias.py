import json
from pathlib import Path

from oinc.db.conexao import caminho_banco


def _arquivo() -> Path:
    return caminho_banco().parent / "preferencias.json"


def ler() -> dict:
    try:
        return json.loads(_arquivo().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def salvar(chave: str, valor) -> None:
    dados = ler()
    dados[chave] = valor
    try:
        _arquivo().write_text(json.dumps(dados), encoding="utf-8")
    except OSError:
        pass
