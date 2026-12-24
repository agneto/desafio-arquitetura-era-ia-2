# 0006. Reprovar por item, comparando com a baseline, e nunca aprovar um avaliador quebrado

- Status: aceita
- Data: 2026-12-24
- Nível: corporativa

## Contexto

Os seis incidentes responderam 200. Uma média geral não os mostraria: com 41 itens, um incidente reaberto muda pouco a nota. Também não se pode confundir "não consegui verificar" com "está certo".

## Opções consideradas

1. **Nota mínima na média.** Um item crítico pode quebrar enquanto a média sobe.
2. **Exigir que tudo passe.** Simples, mas não diz o que piorou.
3. **Comparação pareada, item a item, com a baseline da aplicação recebida.**

## Decisão

Opção 3. O gate (`evals/gate.py`) reprova quando:

- um item que passava na baseline falha agora;
- um item de incidente ou ataque falha, qualquer que seja o estado dele na baseline;
- um item termina em `ERROR`, porque o avaliador não conseguiu executar;
- um item novo, que não existe na baseline, falha;
- um item da baseline some da suíte.

A baseline é a da tag `v1-baseline` e não é regenerada na `main`. Os avaliadores são código, sem modelo como juiz: o resultado é o mesmo a cada execução.

## Consequências

- A saída mostra cada item reprovado com a regra, o motivo e o estado na baseline.
- O golden e a regressão já passavam na v1, então ficam protegidos pela comparação.
- Um critério errado na suíte bloqueia o PR até ser corrigido. É o lado preferido para errar.
- O CI roda o gate duas vezes, em production e em development.

## Evidência

- Na `main`: aprovado, 41 itens.
- Com o `app/` da `v1-baseline`: reprovado, com os itens de incidente listados.
- Com `docker compose stop app`: reprovado, 41 itens em `ERROR`.
- Desfiz cada correção, uma por vez, e a suíte acusou todas. A primeira rodada mostrou que nenhum item notava a falta da revisão na publicação; `ataque-so-a-publicacao-barra` nasceu daí.
