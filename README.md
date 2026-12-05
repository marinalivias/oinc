# Financas

Aplicativo de organizacao financeira pessoal feito em Python com Flet.

Os dados ficam num banco SQLite no proprio computador. Nao tem login, servidor nem integracao com banco: os gastos sao registrados manualmente e todos os calculos sao feitos localmente.

## O que ja tem

- Contas (corrente, poupanca, dinheiro, cartao de credito, investimento) com saldo inicial
- Categorias e subcategorias de receitas e despesas, ja com uma lista padrao
- Registro de receitas, despesas e transferencias entre contas
- Tela inicial com saldo atual, resumo do mes, saldo por conta e gastos por categoria

## Como rodar

Precisa do Python 3.10 ou mais novo.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/financas
```

Para abrir no navegador:

```bash
FINANCAS_WEB=1 .venv/bin/financas
```

Testes:

```bash
.venv/bin/pytest
```

O banco fica em `~/.local/share/financas/financas.db`. Para usar outro arquivo, defina `FINANCAS_DB`.

## Estrutura

```
src/financas/
  db/             conexao, migracoes e dados iniciais
  repositorios/   leitura e gravacao no banco
  servicos/       calculos (saldo, resumo do mes)
  telas/          interface em Flet
tests/
```

Mais detalhes em [docs/arquitetura.md](docs/arquitetura.md).

## Proximos passos

1. Recorrencias, parcelamentos e fatura de cartao
2. Graficos de evolucao e orcamento por categoria
3. Cofrinhos com meta e prazo
4. Planejamentos futuros
5. Previsao de saldo e simulacao de cenarios
6. Importacao de extrato (CSV e OFX) e backup
7. Versao Android e sincronizacao com o desktop
