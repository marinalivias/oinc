<p align="center"><img src="src/oinc/assets/logo.svg" alt="oinc" width="260"></p>

# Oinc

Aplicativo de organização financeira pessoal feito em Python com Flet.

Os dados ficam num banco SQLite no próprio computador. Não tem login, servidor nem integração com banco: os gastos são registrados manualmente e todos os cálculos são feitos localmente.

## O que já tem

- Contas (corrente, poupança, dinheiro, cartão de crédito, investimento) com saldo inicial
- Categorias e subcategorias de receitas e despesas, com cor e ícone, já com uma lista padrão
- Registro de receitas, despesas e transferências entre contas
- Tela inicial com:
  - saldo atual e gráfico da evolução no mês
  - porquinho que reage ao mês (feliz, preocupado ou dormindo)
  - quanto entrou, quanto saiu e quanto ainda dá para gastar por dia
  - gastos por categoria e por dia
  - dicas comparando com o mês anterior
  - últimos lançamentos
- Modo claro e escuro

## Como rodar

Precisa do Python 3.10 ou mais novo.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/oinc
```

Para abrir no navegador:

```bash
OINC_WEB=1 .venv/bin/oinc
```

Testes:

```bash
.venv/bin/pytest
```

O banco fica em `~/.local/share/oinc/oinc.db`. Para usar outro arquivo, defina `OINC_DB`.

## Estrutura

```
src/oinc/
  assets/         ícones, logo, mascotes e fonte
  db/             conexão, migrações e dados iniciais
  repositorios/   leitura e gravação no banco
  servicos/       cálculos (saldo, resumo do mês, dicas)
  telas/          interface em Flet
ferramentas/      script que gera os ícones
tests/
```

Mais detalhes em [docs/arquitetura.md](docs/arquitetura.md) e na [identidade visual](docs/identidade.md).

## Próximos passos

1. Recorrências, parcelamentos e fatura de cartão
2. Tela de gráficos e orçamento por categoria
3. Cofrinhos com meta e prazo
4. Planejamentos futuros
5. Previsão de saldo e simulação de cenários
6. Importação de extrato (CSV e OFX) e backup
7. Versão Android e sincronização com o desktop

A fonte usada é a [Nunito](https://fonts.google.com/specimen/Nunito), sob a licença SIL Open Font License (`src/oinc/assets/fonts/OFL.txt`).
