import random
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from oinc.db.conexao import conectar
from oinc.modelos import Cofrinho, Conta, ContaFixa, Movimentacao
from oinc.repositorios.categorias import RepositorioCategorias
from oinc.repositorios.cofrinhos import RepositorioCofrinhos
from oinc.repositorios.contas import RepositorioContas
from oinc.repositorios.contas_fixas import RepositorioContasFixas
from oinc.repositorios.movimentacoes import RepositorioMovimentacoes
from oinc.servicos.planos import Meta, salvar_meta
from oinc.util import somar_meses

GASTOS = [
    ("Mercado", "Mercado do bairro", 9000, 26000, 4),
    ("Delivery", "Lanche", 3000, 7000, 4),
    ("Restaurante", "Almoço", 3500, 9000, 3),
    ("Aplicativo", "Corrida", 1500, 4500, 5),
    ("Combustível", "Posto", 12000, 22000, 2),
    ("Farmácia", "Farmácia", 2500, 9000, 1),
    ("Passeios", "Cinema", 4000, 9000, 1),
    ("Roupas", "Loja de roupas", 8000, 20000, 1),
    ("Livros", "Livraria", 4000, 9000, 1),
]


def gerar(caminho: Path) -> None:
    if caminho.exists():
        caminho.unlink()
    con = conectar(str(caminho))
    sorte = random.Random(7)
    hoje = date.today()
    categorias = {c.nome: c for c in RepositorioCategorias(con).listar()}
    contas = RepositorioContas(con)
    banco = contas.salvar(Conta(nome="Banco Azul", saldo_inicial=60000, cor="#7FB2E5"))
    carteira = next(c for c in contas.listar() if c.nome == "Carteira")
    carteira.saldo_inicial = 30000
    contas.salvar(carteira)
    cartao = contas.salvar(Conta(nome="Cartão Roxo", tipo="cartao", dia_fechamento=3, dia_vencimento=10, limite=400000, cor="#A89BE6"))
    movs = RepositorioMovimentacoes(con)

    fixas = RepositorioContasFixas(con)
    lista_fixas = [
        fixas.salvar(ContaFixa(descricao="Aluguel", valor=120000, dia=5, categoria_id=categorias["Aluguel"].id, conta_id=banco.id, metodo="pix")),
        fixas.salvar(ContaFixa(descricao="Internet", valor=9990, dia=12, categoria_id=categorias["Contas da casa"].id, conta_id=banco.id, metodo="boleto")),
        fixas.salvar(ContaFixa(descricao="Streaming", valor=3990, dia=18, categoria_id=categorias["Assinaturas"].id, conta_id=cartao.id, metodo="credito")),
        fixas.salvar(ContaFixa(descricao="Curso de inglês", valor=25000, dia=20, categoria_id=categorias["Cursos"].id, conta_id=banco.id, metodo="pix")),
    ]

    for atras in range(11, -1, -1):
        ano, mes = somar_meses(hoje.year, hoje.month, -atras)
        ultimo = hoje.day if atras == 0 else 28
        movs.salvar(Movimentacao(tipo="receita", valor=430000, data=f"{ano}-{mes:02d}-05", conta_id=banco.id, descricao="Salário", categoria_id=categorias["Salário"].id, metodo="pix"))
        if mes % 3 == 0:
            movs.salvar(Movimentacao(tipo="receita", valor=sorte.randint(30000, 80000), data=f"{ano}-{mes:02d}-{min(15, ultimo):02d}", conta_id=banco.id, descricao="Freela", categoria_id=categorias["Renda extra"].id, metodo="pix"))
        for fixa in lista_fixas:
            if fixa.dia <= ultimo:
                fixas.pagar(fixa, ano, mes)
        for nome, descricao, menor, maior, vezes in GASTOS:
            for _ in range(vezes):
                dia = sorte.randint(1, ultimo)
                no_cartao = sorte.random() < 0.45
                movs.salvar(
                    Movimentacao(
                        tipo="despesa",
                        valor=sorte.randint(menor, maior) // 10 * 10,
                        data=f"{ano}-{mes:02d}-{dia:02d}",
                        conta_id=cartao.id if no_cartao else (carteira.id if menor < 5000 and sorte.random() < 0.1 else banco.id),
                        descricao=descricao,
                        categoria_id=categorias[nome].id,
                        metodo="credito" if no_cartao else "pix",
                    )
                )
        if atras > 0:
            movs.salvar(Movimentacao(tipo="transferencia", valor=sorte.randint(110000, 140000), data=f"{ano}-{mes:02d}-10", conta_id=banco.id, conta_destino_id=cartao.id, descricao="Pagamento da fatura"))

    movs.salvar_parcelado(
        Movimentacao(tipo="despesa", valor=360000, data=f"{somar_meses(hoje.year, hoje.month, -2)[0]}-{somar_meses(hoje.year, hoje.month, -2)[1]:02d}-08", conta_id=cartao.id, descricao="Notebook", categoria_id=categorias["Eletrônicos"].id, metodo="credito"),
        10,
    )

    cofres = RepositorioCofrinhos(con)
    viagem = cofres.salvar(Cofrinho(nome="Viagem para a praia", meta=300000, cor="#7CC9B0", icone="beach_access_rounded"))
    reserva = cofres.salvar(Cofrinho(nome="Reserva de emergência", meta=1000000, cor="#F2C14E"))
    for atras in range(6, 0, -1):
        ano, mes = somar_meses(hoje.year, hoje.month, -atras)
        cofres.movimentar(viagem.id, banco.id, 25000, f"{ano}-{mes:02d}-06")
        cofres.movimentar(reserva.id, banco.id, 40000, f"{ano}-{mes:02d}-06")

    mercado = categorias["Alimentação"]
    mercado.limite = 120000
    RepositorioCategorias(con).salvar(mercado)
    ano_meta, mes_meta = somar_meses(hoje.year, hoje.month, 6)
    salvar_meta(con, Meta("Trocar o celular", 250000, ano_meta, mes_meta))
    con.commit()
    con.close()


if __name__ == "__main__":
    gerar(Path(sys.argv[1] if len(sys.argv) > 1 else "demo.db"))
