# 0003. Pôr no início do prompt só o que não muda

- Status: aceita
- Data: 2026-12-24
- Nível: solução

## Contexto

No [INC-04](../incidents/INC-04.md), o custo por chamada foi de US$ 0,00135 para US$ 0,0045, sem erro. A mudança de 12/08 pôs a data e a hora na primeira linha da mensagem de sistema. O provider cobra 10% do preço pelo prefixo que se repete a partir de 1.024 tokens, e o prefixo deixou de se repetir.

A data e a hora precisam continuar em toda chamada.

## Opções consideradas

1. **Tirar a data e a hora.** Desfaz uma feature pedida pelo produto.
2. **Arredondar a hora no início do prompt.** O prefixo se repete por mais tempo, mas o modelo recebe a hora errada.
3. **Mover a data e a hora para depois do prefixo fixo.**

## Decisão

Opção 3. A ordem do prompt vai do que nunca muda ao que sempre muda:

1. mensagem de sistema: só o manual, com cerca de 1.400 tokens;
2. mensagem do usuário: tarefa, pergunta, empresa, **data e hora**, contexto.

Nada variável entra na mensagem de sistema.

## Consequências

- A segunda chamada lê 1.408 tokens do cache do provider. O custo cai 70%, e a duração medida foi de 1.371 ms para 806 ms.
- O prefixo é o mesmo para todas as empresas, então uma aproveita a chamada da outra. Ele não contém dado de ninguém.
- Mudar uma letra do manual invalida o prefixo uma vez, na publicação da versão.
- O cache do provider dura 5 minutos. Com pouco movimento, a primeira chamada de cada período paga o preço cheio.
- Quem mexer em `prompt.py` pode quebrar isso sem perceber. O item da suíte existe para isso.

## Evidência

- INC-04: `inc04-prefixo-no-cache-do-provider` exige `cached_tokens` de pelo menos 1.024 em `/admin/calls`.
- `inc04-etapas-e-tokens-no-trace` exige `gen_ai.usage.cache_read.input_tokens` no span da chamada.
- `inc06-captura-por-ambiente`, em development, exige a data e a hora atuais nas mensagens enviadas ao modelo.
