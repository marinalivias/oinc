# Arquitetura

## Camadas

- `telas`: so monta a interface e chama os repositorios e servicos
- `servicos`: calculos sobre os dados (saldos, resumos, previsoes)
- `repositorios`: leitura, gravacao e validacao de cada tabela
- `db`: conexao, migracoes e dados iniciais

Assim a parte de calculo pode ser testada sem abrir a interface.

## Banco de dados

SQLite. As migracoes ficam em `db/migracoes.py`, numa lista em ordem. A versao atual do banco e guardada em `PRAGMA user_version`, e ao abrir o app so as migracoes que faltam sao aplicadas. Para mudar o banco, adicione um item novo no fim da lista e nunca altere os que ja existem.

### Tabelas

```
conta         id, nome, tipo, saldo_inicial
categoria     id, nome, tipo, pai_id, cor
movimentacao  id, tipo, valor, data, descricao, conta_id, conta_destino_id, categoria_id
```

Todas tem tambem `criado_em`, `atualizado_em` e `excluido`.

### Regras

- Valores sao guardados em centavos, como inteiro. Nunca usar float para dinheiro.
- O valor da movimentacao e sempre positivo. O tipo diz se entra ou sai.
- Transferencia sai de `conta_id` e entra em `conta_destino_id`. Nao tem categoria e nao conta como receita nem despesa no resumo do mes.
- Categorias tem no maximo dois niveis. Nos graficos, a subcategoria soma na categoria principal.
- Datas em ISO (`AAAA-MM-DD`). Horarios de controle em UTC.

## Preparado para sincronizar

A ideia e registrar gastos pelo celular e juntar com o desktop sem depender de servidor. Por isso, desde o inicio:

- Os ids sao UUID, entao celular e desktop podem criar registros ao mesmo tempo sem conflito.
- Nada e apagado de verdade, o registro so recebe `excluido = 1`. Assim a exclusao tambem pode ser enviada para o outro aparelho.
- Todo registro tem `atualizado_em`. Em conflito, vale a edicao mais recente.
- As categorias padrao e a conta Carteira tem ids fixos (UUID v5), entao sao iguais em qualquer aparelho e nao duplicam.

O plano para a sincronizacao e cada aparelho exportar o que mudou desde a ultima vez para um arquivo JSON numa pasta compartilhada (Syncthing, por exemplo), e o outro aparelho ler e mesclar. O arquivo `.db` nao deve ser sincronizado direto, porque pode corromper com edicoes nos dois lados.

## Previsao (planejado)

- Parte certa: recorrencias e parcelas cadastradas, projetadas mes a mes.
- Parte variavel: media dos ultimos meses por categoria, sem contar o que ja e recorrente.
- Cofrinhos e planos entram como saidas futuras.
- Cenarios: aplicar ajustes (cortar uma categoria, uma compra nova) e comparar com a projecao normal.
