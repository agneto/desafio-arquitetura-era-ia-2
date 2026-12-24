# INC-06: CPF e salário na telemetria

Relato original: [incidents](../../incidents/).

## Reprodução

O comando parte da aplicação recebida (tag `v1-baseline`) em ambiente limpo: `docker compose down -v && docker compose up -d --build --wait`.

```bash
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
ask tok-ana "Quantos dias de férias eu tenho?"
sleep 3
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" \
  | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00'
```

## O que foi observado

- A busca encontra o CPF e o salário da Ana, com `APP_ENV=production`.
- Os dois estão no atributo `app.prompt`, que guarda a mensagem inteira enviada ao modelo, com o bloco `[source: colaborador]`.
- A pergunta e a resposta também vão, em `app.question` e `app.answer`.
- Cada trace tem um span só. Dá para ver que a resposta saiu, não em que etapa ela se formou.

## Causa

Versão da tag:

- `app/assistant/main.py`, função `ask`: grava `app.question`, `app.prompt` e `app.answer` sempre, sem olhar o ambiente.
- `app/assistant/telemetry.py`: exporta direto para o Jaeger. Não há um ponto onde o dado possa ser barrado.

## Correção

A aplicação só captura conteúdo em development. Em qualquer ambiente, o Collector redige CPF e salário antes de exportar. O suporte vê o que o assistente recebeu, sem os dois dados.

- ADR da correção: [0005](../adr/0005-telemetria-captura-e-redacao.md)
- Itens da suíte: `inc06-sem-cpf-e-salario-no-jaeger`, `inc06-captura-por-ambiente`
