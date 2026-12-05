# Identidade visual

O mascote e um porquinho cofrinho piscando, com uma moeda caindo na fenda da cabeca.

## Cores

| Nome | Cor | Uso |
| --- | --- | --- |
| Rosa porquinho | `#F4A9BB` | Mascote, destaques suaves, cor principal no modo escuro |
| Rosa forte | `#D9577A` | Cor principal, botoes, nome do app |
| Ameixa | `#3B2232` | Textos e fundo no modo escuro |
| Menta | `#2FA37A` | Receitas e valores positivos |
| Coral | `#E5654B` | Despesas e valores negativos |
| Moeda | `#F2C14E` | Cofrinhos e metas |
| Creme | `#FFF7F2` | Fundo no modo claro |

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
