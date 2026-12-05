import os
import sqlite3
from pathlib import Path

from financas.db.migracoes import migrar
from financas.db.padroes import semear


def caminho_banco() -> Path:
    if os.getenv("FINANCAS_DB"):
        return Path(os.environ["FINANCAS_DB"])
    if os.getenv("FLET_APP_STORAGE_DATA"):
        pasta = Path(os.environ["FLET_APP_STORAGE_DATA"])
    else:
        base = os.getenv("XDG_DATA_HOME") or Path.home() / ".local" / "share"
        pasta = Path(base) / "financas"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta / "financas.db"


def conectar(caminho: str | Path | None = None) -> sqlite3.Connection:
    con = sqlite3.connect(caminho or caminho_banco(), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    migrar(con)
    semear(con)
    return con
