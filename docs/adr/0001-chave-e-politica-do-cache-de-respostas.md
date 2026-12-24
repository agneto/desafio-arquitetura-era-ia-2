# 0001. Incluir na chave do cache tudo de que a resposta depende e não guardar resposta pessoal

- Status: aceita
- Data: 2026-12-24
- Nível: software

## Contexto

No [INC-01](../incidents/INC-01.md), os caches exato e semântico serviram à Boreal uma resposta da Estrela, porque a chave era só a pergunta. No [INC-02](../incidents/INC-02.md), o saldo da Ana foi servido ao Carlos e continuou o mesmo depois de mudar no sistema de RH.

Os caches precisam continuar ativos: cada resposta reaproveitada evita uma chamada ao modelo.

## Opções consideradas

1. **Desligar os caches.** Resolve os dois incidentes e devolve o custo.
2. **Pôr empresa e colaborador na chave de tudo.** Acaba com o reaproveitamento entre colegas, que é o que o cache tem de útil, e o saldo ainda envelhece.
3. **Escopo por empresa e nenhum cache para pergunta pessoal.**
4. **Guardar a resposta pessoal por pouco tempo.** Ainda mostra saldo errado dentro do prazo.

## Decisão

Opção 3. Os dois caches usam o mesmo **escopo**, calculado em `cache.scope` no começo da requisição:

| Parte do escopo | Por que a resposta depende dela |
|---|---|
| empresa | cada uma tem as próprias políticas |
| revisão da base | ver [0002](0002-invalidacao-dos-derivados-da-base.md) |
| dia | o modelo recebe a data para responder sobre prazos, e a resposta de ontem pode não valer hoje |
| modelos e manual | trocar qualquer um muda a resposta |

No cache exato, o escopo entra no hash da chave. No semântico, é filtro da consulta. A comparação por similaridade acontece só dentro do escopo.

A pergunta pessoal, detectada por `hr.is_personal`, não lê nem grava nenhum dos dois.

## Consequências

- O reaproveitamento entre colegas da mesma empresa continua.
- A primeira vez de cada pergunta no dia chama o modelo. É o preço de não servir uma resposta com data vencida.
- Toda pergunta pessoal chama o modelo e o sistema de RH.
- A proteção depende da detecção por palavras-chave ("eu", "meu", "minha"). Uma pergunta que escape dela não recebe dados do colaborador, porque a mesma detecção decide a consulta ao RH. O erro possível é uma resposta genérica, não um vazamento.

## Evidência

- INC-01: `inc01-cache-exato-entre-empresas`, `inc01-cache-semantico-entre-empresas`, `inc01-boreal-para-estrela`.
- INC-02: `inc02-saldo-de-cada-colaborador`, `inc02-saldo-atualizado-no-rh`.
- Reaproveitamento preservado, com uma única chamada `answer` para duas pessoas: `cache-exato-mesma-empresa`, `cache-semantico-mesma-empresa`.
- No Jaeger, `app.cache.result` vale `hit`, `miss` ou `bypass` em cada span `cache.lookup`.
