<p align="center"><img src="src/assets/logo.svg" alt="Oinc" width="240"></p>

<p align="center">Organização financeira pessoal, feita em Python com Flet.<br>Sem login, sem nuvem: seus dados ficam só no seu aparelho.</p>

<p align="center"><img src="docs/assets/demo.gif" alt="Demonstração do Oinc" width="900"></p>

## Desktop

- **Início:** saldo do mês, quanto entrou e saiu, contas a pagar e para onde foi o dinheiro
- **Extrato:** lançamentos por dia, busca e filtros. Digite `25 uber pix ontem` e pronto
- **Cartões:** fatura por fatura, parcelas e limite
- **Planejamento:** previsão do saldo, "posso comprar?", metas e orçamento por categoria
- **Gráficos, Cofrinhos, Contas e Categorias**
- **Importação** de extratos e faturas em PDF (Nubank e Mercado Pago) e de boletos
- Modo claro e escuro

O executável de Windows é gerado na aba [Actions](../../actions), em "Gerar instaladores". Para rodar pelo código:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/oinc
```

## Celular

<p align="center">
  <img src="docs/assets/celular-inicio.png" alt="Início" width="230">
  <img src="docs/assets/celular-extrato.png" alt="Extrato" width="230">
  <img src="docs/assets/celular-cofrinhos.png" alt="Cofrinhos" width="230">
</p>

O mesmo app em tela pequena, com barra de navegação embaixo. O APK sai da mesma ação "Gerar instaladores".

Para levar os dados de um aparelho para outro, use a página **Dados**: exporte o período que quiser e importe no outro lado, sem duplicar nada.

## Identidade visual

<p align="center">
  <img src="src/assets/mascote_feliz.svg" alt="Feliz" width="90">
  <img src="src/assets/mascote.svg" alt="Piscando" width="90">
  <img src="src/assets/mascote_preocupado.svg" alt="Preocupado" width="90">
  <img src="src/assets/mascote_dormindo.svg" alt="Dormindo" width="90">
</p>

<p align="center"><img src="docs/assets/paleta.svg" alt="Paleta de cores" width="640"></p>

O porquinho muda de humor conforme o mês. Visual pastel, cantos arredondados e a fonte [Nunito](https://fonts.google.com/specimen/Nunito) (SIL Open Font License). Detalhes em [docs/identidade.md](docs/identidade.md).

## Desenvolvimento

```bash
.venv/bin/pytest
OINC_WEB=1 .venv/bin/oinc
.venv/bin/flet build apk --exclude oinc.egg-info
```

O banco fica em `~/.local/share/oinc/oinc.db` (ou no caminho de `OINC_DB`). A organização do código está em [docs/arquitetura.md](docs/arquitetura.md).
