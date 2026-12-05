# Identidade visual

O mascote é um porquinho cofrinho piscando, com uma moeda caindo na fenda da cabeça. Na tela inicial ele muda de humor conforme o mês: feliz quando sobra dinheiro, preocupado quando sai mais do que entra e dormindo quando ainda não há lançamentos.

## Fonte

Nunito, nos pesos 400, 600, 700 e 800, em `src/oinc/assets/fonts`. Como o Flet registra um arquivo por família, cada peso tem um nome próprio (`Nunito`, `NunitoSemiBold`, `NunitoBold`, `NunitoBlack`), definidos em `telas/tema.py`.

## Estilo das telas

Visual pastel e divertido, com cantos bem arredondados, cards brancos sobre fundo creme e destaques em tons pastel. Tem modo claro e escuro: segue o sistema e pode ser trocado pelo botão no menu lateral. A escolha fica salva.

As cores ficam em `src/oinc/telas/tema.py`, como papéis do tema (primary, secondary, error...). Assim cada tela usa o papel e a cor certa aparece nos dois modos.

| Papel | Claro | Escuro | Uso |
| --- | --- | --- | --- |
| primary | `#D9577A` | `#F4A9BB` | Botão principal e gráfico do saldo |
| primary_container | `#FBD9E2` | `#4A2634` | Card de saldo |
| secondary | `#2E8A63` | `#8FDDB8` | Valores que entram |
| secondary_container | `#CFEFE0` | `#1F3D31` | Card de entradas |
| error | `#D2553F` | `#F59A85` | Valores que saem |
| error_container | `#FFDCCF` | `#4A2A22` | Card de saídas |
| tertiary | `#B8860B` | `#F2C14E` | Cofrinhos e metas |
| surface | `#FFF2E8` | `#1C1519` | Fundo |
| on_surface | `#3B2232` | `#F6E9EE` | Texto |

As categorias usam tons pastel médios (lilás, laranja, azul, menta, coral...) e cada uma tem um ícone.

## Arquivos

Ficam em `src/oinc/assets`:

- `icone.svg`: ícone principal, fundo branco
- `icone_escuro.svg`: ícone com fundo ameixa
- `contorno.svg`: versão em contorno para tamanhos pequenos
- `mascote.svg`: porquinho piscando, sem fundo
- `mascote_feliz.svg`, `mascote_preocupado.svg` e `mascote_dormindo.svg`: humores da tela inicial
- `logo.svg` e `logo_escuro.svg`: mascote com o nome
- `icon.png` e `favicon.png`: usados pelo Flet no app e na versão web

Todos são gerados por `ferramentas/gerar_icones.py`. Para mudar algo, edite o script e rode:

```bash
.venv/bin/python ferramentas/gerar_icones.py
```
