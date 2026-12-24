# INC-04: custo triplicado, sem erro

Relato original: [incidents](../../incidents/).

## Reprodução

O comando parte da aplicação recebida (tag `v1-baseline`) em ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
curl -s -X POST localhost:8090/admin/reset
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"
```

## O que foi observado

Segunda chamada `answer`, na aplicação recebida e na corrigida:

| | `input_tokens` | `cached_tokens` | Custo (US$) | Duração |
|---|---|---|---|---|
| Recebida | 1.643 | 0 | 0,00452 | 1.371 ms |
| Corrigida | 1.642 | 1.408 | 0,00135 | 806 ms |

O relato do Financeiro dá US$ 0,00135 por chamada até 11/08 (1,59 / 1.180) e US$ 0,00449 depois (5,43 / 1.210). São os mesmos valores.

## Causa

`app/assistant/prompt.py`, versão da tag, função `system_prompt`: a data e a hora entram na primeira linha da mensagem de sistema, antes do manual. O `app/CHANGELOG.md` registra essa mudança em 2026-08-12, o dia em que o custo subiu.

O cache do provider reaproveita só o prefixo idêntico. Com microssegundos no começo, nenhuma chamada tem prefixo igual ao de outra, e o manual é cobrado inteiro toda vez.

## Correção

A mensagem de sistema voltou a ser só o manual, que não muda. A data e a hora vão na mensagem do usuário, depois do prefixo. O span da chamada mostra `gen_ai.usage.cache_read.input_tokens`, o número que teria revelado o problema.

- ADR da correção: [0003](../adr/0003-estrutura-do-prompt-para-o-cache-do-provider.md)
- Itens da suíte: `inc04-prefixo-no-cache-do-provider`, `inc04-etapas-e-tokens-no-trace`. Em development, `inc06-captura-por-ambiente` confere que a data e a hora continuam chegando ao modelo.
