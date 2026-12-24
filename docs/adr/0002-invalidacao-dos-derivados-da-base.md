# 0002. Mudar documento, índice e caches na mesma transação

- Status: aceita
- Data: 2026-12-24
- Nível: solução

## Contexto

No [INC-03](../incidents/INC-03.md), o RH removeu um documento e o assistente continuou a citá-lo. Dois derivados ficaram para trás: os trechos no índice, que a reindexação não apagava, e as respostas nos caches. Corrigir só um deles mantém o incidente.

## Opções consideradas

1. **Validade curta para os caches.** O benefício revogado continua valendo até o prazo vencer, e o índice segue errado.
2. **Apagar só as respostas que citam o documento.** Não alcança um "não encontrei" que um documento novo passaria a responder, nem a resposta que mudaria com o documento alterado.
3. **Invalidar todas as respostas da empresa a cada mudança na base.**
4. **Reindexar em segundo plano.** Abre uma janela com documento removido e resposta antiga.

## Decisão

Opção 3, com tudo na mesma transação do Postgres. `knowledge.publish` e `knowledge.revoke`:

1. aumentam a revisão da base da empresa (`kb_revisions`) e apagam as respostas dela;
2. gravam ou removem o documento;
3. chamam `reindex`, que deixa o índice igual aos documentos: inclui, troca e **remove**.

A revisão faz parte do escopo do cache ([0001](0001-chave-e-politica-do-cache-de-respostas.md)). Uma pergunta que começou antes da mudança grava a resposta na revisão antiga, que ninguém mais lê. Apagar as linhas sozinho não cobriria esse caso.

## Consequências

- Se o provider de embeddings falhar, nada muda: o documento anterior continua no ar e o RH recebe erro.
- Publicar qualquer documento esvazia o cache daquela empresa. Com poucas publicações por mês, o custo é pequeno; com publicação constante, valeria rever.
- Republicar o mesmo conteúdo também esvazia o cache. O índice não é refeito nesse caso.
- A outra empresa não é afetada.
- A linha da revisão é bloqueada durante a publicação. Duas publicações simultâneas da mesma empresa esperam uma pela outra.

## Evidência

- INC-03: `inc03-revogado-pergunta-ja-feita`, `inc03-revogado-pergunta-nova`, `inc03-versao-nova-pergunta-ja-feita`.
- A resposta do `DELETE` lista o documento em `reindex.removed`.
- `SELECT count(*) FROM chunks WHERE doc_id = 'auxilio-academia'` devolve 0 depois da remoção.
