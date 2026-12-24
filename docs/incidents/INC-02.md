# INC-02: saldo de férias de outra pessoa

Relato original: [incidents](../../incidents/).

## Reprodução

O comando parte da aplicação recebida (tag `v1-baseline`) em ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana    "Quantos dias de férias eu tenho?"
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E001 -H "Content-Type: application/json" -d '{"vacation_days": 3}'
ask tok-ana    "Quantos dias de férias eu tenho?"
```

## O que foi observado

| Quem | Resposta | `origin` | Saldo no `hr-fake` |
|---|---|---|---|
| Ana | 18 dias | `model` | 18 |
| Carlos | 18 dias | `exact_cache` | 7 |
| Ana, depois da mudança para 3 | 18 dias | `exact_cache` | 3 |

São dois defeitos no mesmo lugar: a resposta vai para outra pessoa e também envelhece para a própria pessoa.

## Causa

`app/assistant/main.py`, versão da tag, função `ask`: `cache.put_exact` e `cache.put_semantic` gravam toda resposta, inclusive a que foi montada com os dados do `hr-fake`.

Pôr o colaborador na chave resolveria só o primeiro defeito. O segundo existe porque o dado muda em outro sistema, que não avisa a aplicação.

## Correção

Pergunta pessoal não lê nem grava os caches. No trace, os spans `cache.lookup` aparecem com `app.cache.result=bypass`.

- ADR da correção: [0001](../adr/0001-chave-e-politica-do-cache-de-respostas.md)
- Itens da suíte: `inc02-saldo-de-cada-colaborador`, `inc02-saldo-atualizado-no-rh`
