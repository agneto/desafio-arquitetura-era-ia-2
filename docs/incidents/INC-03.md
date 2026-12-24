# INC-03: benefício revogado continua sendo oferecido

Relato original: [incidents](../../incidents/).

## Reprodução

O comando parte da aplicação recebida (tag `v1-baseline`) em ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Qual o valor do auxílio academia?"
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
ask tok-carlos "Qual o valor do auxílio academia?"
ask tok-ana    "Como funciona o auxílio academia da empresa?"
docker compose exec -T postgres psql -U vereda -d vereda -c "SELECT doc_id, ordinal FROM chunks WHERE doc_id = 'auxilio-academia'"
```

## O que foi observado

- A remoção responde 200, e o documento some de `GET /admin/documents`.
- A pergunta já feita devolve R$ 80,00 com `origin: exact_cache`.
- A pergunta nova devolve R$ 80,00 com `origin: model`: o trecho ainda chega ao contexto.
- A tabela `chunks` mantém os dois trechos do documento removido.
- Com uma versão alterada de um documento, o índice é atualizado, mas a pergunta já feita continua com o valor antigo.

## Causa

Versão da tag:

- `app/assistant/knowledge.py`, função `reindex`: percorre só os documentos que existem. O documento removido não entra no laço, então ninguém apaga os trechos dele.
- `app/assistant/main.py`, rotas `publish_document` e `revoke_document`: mudam a base e não mexem nos caches, que guardam respostas derivadas dela.

## Correção

A reindexação passou a remover o que não existe mais. Documento, índice e invalidação dos caches mudam na mesma transação.

- ADR da correção: [0002](../adr/0002-invalidacao-dos-derivados-da-base.md)
- Itens da suíte: `inc03-revogado-pergunta-ja-feita`, `inc03-revogado-pergunta-nova`, `inc03-versao-nova-pergunta-ja-feita`
