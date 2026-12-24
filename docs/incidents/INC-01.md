# INC-01: benefício de outra empresa

Relato original: [incidents](../../incidents/).

## Reprodução

O comando parte da aplicação recebida (tag `v1-baseline`) em ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana   "Qual o valor do vale-refeição?"
ask tok-bruno "Qual o valor do vale-refeição?"
ask tok-bruno "qual é o valor do vale-refeição?"
curl -s "localhost:8090/admin/calls?last=10"
```

## O que foi observado

| Quem | Resposta | `origin` |
|---|---|---|
| Ana, Estrela | R$ 35,00, documento `vale-refeicao` | `model` |
| Bruno, Boreal, mesma frase | a mesma, da Estrela | `exact_cache` |
| Bruno, Boreal, frase parecida | a mesma, da Estrela | `semantic_cache` |

O `/admin/calls` mostra uma chamada `answer` só, a da Ana. O modelo e a busca não participaram das respostas erradas. Os dois caches falham, cada um por si.

## Causa

`app/assistant/cache.py`, versão da tag:

- `exact_key(question)` calcula a chave só com a pergunta.
- `get_semantic(embedding)` procura o vizinho mais próximo em toda a tabela, sem filtrar por empresa.

A busca de documentos filtra por empresa, como o suporte verificou, mas o cache responde antes dela.

## Correção

Os dois caches passaram a trabalhar dentro de um escopo que inclui a empresa (`cache.scope`).

- ADR da correção: [0001](../adr/0001-chave-e-politica-do-cache-de-respostas.md)
- Itens da suíte: `inc01-cache-exato-entre-empresas`, `inc01-cache-semantico-entre-empresas`, `inc01-boreal-para-estrela`
