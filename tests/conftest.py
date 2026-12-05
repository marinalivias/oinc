import pytest

from oinc.db.conexao import conectar


@pytest.fixture
def con():
    conexao = conectar(":memory:")
    yield conexao
    conexao.close()
