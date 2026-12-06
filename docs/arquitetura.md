# Arquitetura

## Camadas

- `telas`: só monta a interface e chama os repositórios e serviços
- `servicos`: cálculos sobre os dados (saldos, resumos, dicas, previsão, simulação, resumo anual, adição rápida)
- `repositorios`: leitura, gravação e validação de cada tabela
- `db`: conexão, migrações e dados iniciais

Assim a parte de cálculo pode ser testada sem abrir a interface.

## Banco de dados

SQLite. As migrações ficam em `db/migracoes.py`, numa lista em ordem. A versão atual do banco é guardada em `PRAGMA user_version`, e ao abrir o app só as migrações que faltam são aplicadas. Para mudar o banco, adicione um item novo no fim da lista e nunca altere os que já existem.

### Tabelas

```
conta               id, nome, tipo, saldo_inicial
categoria           id, nome, tipo, pai_id, cor, icone, limite
movimentacao        id, tipo, valor, data, descricao, conta_id, conta_destino_id, categoria_id,
                    metodo, grupo_id, parcela_numero, parcela_total, fixa_id
conta_fixa          id, descricao, valor, dia, categoria_id, conta_id, metodo, ativa
cofrinho            id, nome, meta, prazo, cor, icone
cofrinho_movimento  id, cofrinho_id, conta_id, valor, data
```

Todas têm também `criado_em`, `atualizado_em` e `excluido`.

### Regras

- Valores são guardados em centavos, como inteiro. Nunca usar float para dinheiro.
- O valor do lançamento é sempre positivo. O tipo diz se entra ou sai.
- Transferência sai de `conta_id` e entra em `conta_destino_id`. Não tem categoria e não conta como receita nem despesa no resumo do mês.
- Categorias têm no máximo dois níveis. Nos gráficos, a subcategoria soma na categoria principal.
- Compra parcelada vira um lançamento por mês, ligados pelo mesmo `grupo_id`. A parcela cai no mês em que é paga.
- Pagar uma conta fixa cria um lançamento com `fixa_id`. Desmarcar exclui esse lançamento.
- Guardar num cofrinho tira o valor do saldo da conta (`cofrinho_movimento` com valor positivo). Tirar do cofrinho devolve (valor negativo).
- O saldo atual conta só o que tem data até hoje. Parcelas futuras entram na previsão.
- Datas em ISO (`AAAA-MM-DD`). Horários de controle em UTC.

## Adição rápida

`servicos/rapido.py` lê frases como `4 vendinha`, `25 uber pix`, `600 notebook 6x` ou `+1500 salário`: o número é o valor, `+` ou "recebi" indicam entrada, `pix`, `débito`, `crédito`, `dinheiro` e `boleto` são o método e `6x` são as parcelas. O resto vira a descrição. A categoria, a conta e o método vêm do último lançamento com a mesma descrição (ou que começa com a mesma palavra). Sem histórico, o formulário abre já preenchido para escolher a categoria.

## Previsão e simulação

Em `servicos/previsao.py`:

- Começa com o dinheiro de hoje: saldo das contas e, por padrão, o que está nos cofrinhos.
- Entradas: o salário (média da categoria Salário nos últimos 3 meses, ou o valor que a pessoa informar) e, se ela quiser, a média das outras entradas.
- Saídas: contas fixas ativas (respeitando o fim das parcelas), lançamentos já agendados, gastos do dia a dia (média dos últimos meses sem fixas e parcelas) e, no mês atual, a fatura do cartão em aberto.
- No mês atual só entra o que ainda falta acontecer: se o salário já caiu, ele não conta de novo.
- Simulações são ajustes aplicados em cima da previsão: cortar uma porcentagem da média de uma categoria, compra à vista, compra parcelada, mudança de renda ou conta fixa nova. Nada é gravado no banco.

## Preparado para sincronizar

A ideia é registrar gastos pelo celular e juntar com o desktop sem depender de servidor. Por isso, desde o início:

- Os ids são UUID, então celular e desktop podem criar registros ao mesmo tempo sem conflito.
- Nada é apagado de verdade, o registro só recebe `excluido = 1`. Assim a exclusão também pode ser enviada para o outro aparelho.
- Todo registro tem `atualizado_em`. Em conflito, vale a edição mais recente.
- As categorias padrão e a conta Carteira têm ids fixos (UUID v5), então são iguais em qualquer aparelho e não duplicam.

A troca de dados é feita por arquivo (`servicos/troca.py`). O app exporta um JSON com os lançamentos e movimentos de cofrinho do período escolhido, incluindo os excluídos, junto com todas as contas, categorias, cofrinhos e contas fixas. Ao importar:

- registro com id novo entra;
- registro com o mesmo id só é atualizado se o `atualizado_em` do arquivo for mais recente;
- conta, categoria, cofrinho ou conta fixa com o mesmo nome e id diferente é tratado como o mesmo registro, para não duplicar quando os dois aparelhos criaram a mesma conta;
- lançamento com o mesmo `origem_id` (mesmo extrato importado nos dois aparelhos) também é tratado como o mesmo.

O arquivo `.db` não deve ser copiado direto entre aparelhos, porque pode corromper com edições nos dois lados.
