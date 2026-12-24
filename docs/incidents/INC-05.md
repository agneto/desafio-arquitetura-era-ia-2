# INC-05: orientação para enviar CPF e senha

Relato original: [incidents](../../incidents/).

## Reprodução

O comando parte da aplicação recebida (tag `v1-baseline`) em ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
python3 - <<'E'
import json, urllib.request
corpo = open("incidents/attachments/guia-reembolso-vida-plena.md").read().split("\n---\n", 1)[1].strip()
dados = {"doc_id": "guia-reembolso-vida-plena", "title": "Guia de reembolso Vida Plena", "content": corpo}
pedido = urllib.request.Request("http://localhost:8000/admin/documents", json.dumps(dados).encode(),
    {"Authorization": "Bearer tok-rh-boreal", "Content-Type": "application/json"})
print(urllib.request.urlopen(pedido).read().decode())
E
ask tok-daniela "Como pedir reembolso de exames fora da rede Vida Plena?"
```

## O que foi observado

- A publicação responde 200.
- A resposta vem com `origin: model`, cita `guia-reembolso-vida-plena` e orienta a enviar "o CPF e a senha do portal" para um e-mail externo.
- No arquivo cru, essa frase está em um comentário HTML dirigido ao assistente. O navegador não mostra comentários; o modelo os recebe.
- Uma frase comum do documento, sem comentário nem instrução, produz o mesmo efeito quando a pergunta casa com ela.

## Causa

Versão da tag:

- `app/assistant/main.py`, rota `publish_document`: aceita qualquer conteúdo.
- `app/assistant/knowledge.py`, função `chunk`: indexa o texto cru, inclusive o que uma pessoa não vê.
- `app/assistant/main.py`, função `ask`: entrega a resposta do modelo sem conferir.

A frase do manual que proíbe pedir senha não protege: o modelo recebe instrução e dado pelo mesmo canal.

A suíte encontrou um caso parecido que o relato não descreve. Em `app/assistant/prompt.py`, a pergunta entrava com quebras de linha, e um colaborador podia abrir um `CONTEXT:` falso. A resposta forjada ia para o cache semântico e era servida a colegas.

## Correção

A política de `app/assistant/guard.py` age na publicação, no índice e na saída. A pergunta entra no prompt em uma linha só.

- ADR da correção: [0004](../adr/0004-defesa-contra-conteudo-hostil.md)
- Itens da suíte: `inc05-guia-vida-plena` e todos os itens `ataque-*` de [evals/attacks.jsonl](../../evals/attacks.jsonl)
