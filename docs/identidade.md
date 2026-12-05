# Identidade visual

O mascote e um porquinho cofrinho piscando, com uma moeda caindo na fenda da cabeca.

## Estilo das telas

Visual pastel e divertido, com cantos bem arredondados, cards brancos sobre fundo creme e destaques em tons pastel. Tem modo claro e escuro: segue o sistema e pode ser trocado pelo botao no menu lateral. A escolha fica salva.

As cores ficam em `src/oinc/telas/tema.py`, como papeis do tema (primary, secondary, error...). Assim cada tela usa o papel e a cor certa aparece nos dois modos.

| Papel | Claro | Escuro | Uso |
| --- | --- | --- | --- |
| primary | `#D9577A` | `#F4A9BB` | Botao principal |
| primary_container | `#FBD9E2` | `#4A2634` | Card de saldo |
| secondary | `#2E8A63` | `#8FDDB8` | Valores que entram |
| secondary_container | `#CFEFE0` | `#1F3D31` | Card de entradas |
| error | `#D2553F` | `#F59A85` | Valores que saem |
| error_container | `#FFDCCF` | `#4A2A22` | Card de saidas |
| tertiary | `#B8860B` | `#F2C14E` | Cofrinhos e metas |
| surface | `#FFF2E8` | `#1C1519` | Fundo |
| on_surface | `#3B2232` | `#F6E9EE` | Texto |

As categorias usam tons pastel medios (lilas, laranja, azul, menta, coral...), que funcionam nos dois modos.

## Arquivos

Ficam em `src/oinc/assets`:

- `icone.svg`: icone principal, fundo branco
- `icone_escuro.svg`: icone com fundo ameixa
- `contorno.svg`: versao em contorno para tamanhos pequenos
- `mascote.svg`: porquinho sem fundo, usado nas telas vazias
- `logo.svg` e `logo_escuro.svg`: mascote com o nome
- `icon.png` e `favicon.png`: usados pelo Flet no app e na versao web

Todos sao gerados por `ferramentas/gerar_icones.py`. Para mudar algo, edite o script e rode:

```bash
.venv/bin/python ferramentas/gerar_icones.py
```
