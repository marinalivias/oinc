import pytest

from oinc.db.conexao import conectar


@pytest.fixture(autouse=True)
def banco_separado(tmp_path, monkeypatch):
    monkeypatch.setenv("OINC_DB", str(tmp_path / "teste.db"))


@pytest.fixture
def con():
    conexao = conectar(":memory:")
    yield conexao
    conexao.close()
