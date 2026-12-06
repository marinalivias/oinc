<p align="center"><img src="src/assets/logo.svg" alt="oinc" width="260"></p>

# Oinc

Aplicativo de organização financeira pessoal feito em Python com Flet.

Os dados ficam num banco SQLite no próprio computador. Não tem login, servidor nem integração com banco: os gastos são registrados manualmente e todos os cálculos são feitos localmente.

<p align="center"><img src="docs/assets/demo.gif" alt="Demonstração do Oinc" width="900"></p>

<p align="center">
  <img src="docs/assets/celular-inicio.png" alt="Início no celular" width="240">
  <img src="docs/assets/celular-extrato.png" alt="Extrato no celular" width="240">
  <img src="docs/assets/celular-cofrinhos.png" alt="Cofrinhos no celular" width="240">
</p>

## O que já tem

- **Adição rápida:** escreva `4 vendinha`, `25 uber pix ontem`, `80 mercado 12/11`, `600 notebook 6x` ou `+1500 salário` e aperte Enter. O app aprende a categoria, a conta e o método pelo histórico.
- **Lançamentos:** entradas, gastos e transferências, agrupados por dia, com um resumo ao lado, com método de pagamento (Pix, débito, crédito, dinheiro, boleto), compras parceladas no crédito e busca em todos os meses
- **Contas fixas:** cadastradas uma vez, aparecem todo mês no Início para marcar como pagas
- **Categorias:** cards com o gasto do mês, a média dos meses anteriores e um limite mensal opcional. Clicando, mostra os últimos 6 meses e os lançamentos.
- **Planejamento**, em abas:
  - previsão do saldo para 3, 6 ou 12 meses, com o detalhe de cada mês
  - simular: "posso comprar?" e cenários salvos para comparar no gráfico
  - metas: quanto quer ter e até quando, e quanto guardar por mês para chegar lá
  - orçamento: limite por categoria e quanto já foi gasto no mês
  - contas fixas, inclusive com mudança de valor a partir de um mês
- **Gráficos:**
  - o ano mês a mês, médias de renda e gastos, gastos por categoria e por forma de pagamento
  - histórico de todos os meses
- **Cartões:** fatura por fatura, com situação (aberta, fechada, paga, atrasada), compras e parcelas, gastos por categoria, limite usado e pagamento da fatura sem contar o gasto duas vezes
- **Importar extrato:** lê o PDF do extrato do Nubank e do Mercado Pago e o PDF da fatura do cartão Nubank, reconhece transferências entre as suas contas, caixinhas e contas fixas, e não duplica se importar de novo
- **Dados:** tudo fica só no aparelho, sem internet nem nuvem. Nessa página você:
  - exporta um arquivo com os dados do período que escolher e importa em outro aparelho, sem duplicar e respeitando o que foi editado ou excluído do outro lado
  - importa extratos e faturas
  - importa boletos em PDF: o app lê a linha digitável e abre o lançamento com valor, vencimento e quem cobra
- **Celular:** a mesma tela adaptada para telas pequenas, com barra de navegação embaixo
- **Cofrinhos:** metas com prazo, quanto guardar por mês, atualização do saldo com o rendimento, zerar quando quiser, guardar ou tirar sem mexer na conta e escolher se o cofrinho conta no saldo atual
- **Tela inicial:**
  - saldo e evolução no mês
  - porquinho que reage ao mês
  - visão do mês ou do ano inteiro
  - quanto ainda falta pagar no mês
  - contas do mês
  - dicas comparando com o mês anterior
- Modo claro e escuro

## Como rodar

Precisa do Python 3.10 ou mais novo.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/oinc
```

Para colocar o Oinc no menu do sistema (Linux), com ícone:

```bash
.venv/bin/python ferramentas/instalar_atalho.py
```

Para abrir no navegador:

```bash
OINC_WEB=1 .venv/bin/oinc
```

Para gerar o APK ou o executável de Windows, rode a ação "Gerar instaladores" na aba Actions do GitHub. Localmente, com o Flutter instalado:

```bash
.venv/bin/flet build apk --exclude oinc.egg-info
```

Testes:

```bash
.venv/bin/pytest
```

O banco fica em `~/.local/share/oinc/oinc.db`. Para usar outro arquivo, defina `OINC_DB`.

## Estrutura

```
src/
  main.py         entrada usada pelo flet build
  assets/         ícones, logo, mascotes e fonte
src/oinc/
  db/             conexão, migrações e dados iniciais
  repositorios/   leitura e gravação no banco
  servicos/       cálculos (saldo, dicas, previsão, simulação, resumo anual)
  telas/          interface em Flet
ferramentas/      ícones, atalho no Linux e dados fictícios para demonstração
tests/
```

Mais detalhes em [docs/arquitetura.md](docs/arquitetura.md) e na [identidade visual](docs/identidade.md).

A fonte usada é a [Nunito](https://fonts.google.com/specimen/Nunito), sob a licença SIL Open Font License (`src/assets/fonts/OFL.txt`).
