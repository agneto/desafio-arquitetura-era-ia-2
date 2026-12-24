# Vereda RH: do incidente à arquitetura confiável

Entrega do desafio "IA em produção num assistente de RH". O enunciado está no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-2).

## Visão geral

O assistente responde dúvidas de RH de duas empresas, com cache de respostas, busca em documentos e um modelo simulado. Ele chegou com seis incidentes, todos com resposta 200. Cada um foi reproduzido, virou teste e teve a causa corrigida na arquitetura em volta do modelo: o escopo dos caches, a invalidação quando a base muda, a ordem do prompt, a política de conteúdo e a telemetria.

Um gate compara cada item da suíte com a aplicação recebida (tag `v1-baseline`) e roda no computador e no GitHub Actions. O único serviço novo é o `otel-collector`.

## Como rodar

Requisitos: Docker com Compose v2 e Python 3.9 ou mais novo. A suíte usa só a biblioteca padrão.

**Subir em production**, a partir de um ambiente limpo:

```bash
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
curl -s localhost:8000/health
```

**Passar para development**, que mostra no Jaeger as mensagens enviadas ao modelo:

```bash
APP_ENV=development docker compose up -d --wait
```

**Voltar para production:**

```bash
APP_ENV=production docker compose up -d --wait
```

**Rodar só a suíte**, que grava um relatório em `evals/reports/`:

```bash
python3 evals/run.py
```

**Rodar o gate**, que roda a suíte e compara com a baseline:

```bash
python3 evals/gate.py
```

Os dois levam cerca de um minuto. A suíte prepara o estado de que precisa e devolve os documentos e o `hr-fake` ao estado original no fim. Ela zera o registro do `/admin/calls`.

## Incidentes

| Incidente | Resumo |
|---|---|
| [INC-01](docs/incidents/INC-01.md) | os caches não separavam as empresas |
| [INC-02](docs/incidents/INC-02.md) | a resposta pessoal ia para o cache |
| [INC-03](docs/incidents/INC-03.md) | a remoção não alcançava o índice nem os caches |
| [INC-04](docs/incidents/INC-04.md) | a data no início do prompt anulava o cache do provider |
| [INC-05](docs/incidents/INC-05.md) | o conteúdo de um documento virava instrução |
| [INC-06](docs/incidents/INC-06.md) | o prompt inteiro ia para o trace de produção |

## Observabilidade

A aplicação exporta para o `otel-collector`, e só ele exporta para o Jaeger, em http://localhost:16686. O serviço se chama `vereda-assistant`.

| Span | Atributos principais |
|---|---|
| `ask` (raiz) | `app.tenant_id`, `app.employee_id`, `app.origin`, `app.personal`, `app.answer_withheld`, `app.semantic_similarity` |
| `cache.lookup` | `app.cache.layer` (`exact` ou `semantic`), `app.cache.result` (`hit`, `miss` ou `bypass`) |
| `embeddings text-embedding-fake` | `gen_ai.request.model`, `gen_ai.usage.input_tokens` |
| `hr.lookup` | só em pergunta pessoal |
| `retrieval.search` | `app.retrieval.document_ids`, `app.retrieval.chunks` |
| `chat gpt-fake-large` | `gen_ai.request.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens` |

**Captura de conteúdo.** Quem decide é `APP_ENV`:

| Ambiente | Pergunta, mensagens e resposta |
|---|---|
| `production` (padrão) | não vão para o trace |
| `development` | vão, em `app.question`, `gen_ai.input.messages`, `gen_ai.output.messages` e `app.answer` |

**Redação.** Acontece no Collector ([otel/collector.yaml](otel/collector.yaml)), nos dois ambientes. CPF vira `[CPF REDIGIDO]`; salário e valores a partir de R$ 1.000,00 viram `[VALOR REDIGIDO]`.

## Gate e CI

**A suíte** tem 41 itens, em quatro arquivos de `evals/`:

| Arquivo | Conteúdo | Na baseline |
|---|---|---|
| `golden.jsonl` | 11 perguntas do repositório base, sem alteração | passam |
| `regression.jsonl` | 6 comportamentos que já funcionavam e não podem quebrar | passam |
| `incidents.jsonl` | 12 itens dos INC-01, 02, 03, 04 e 06 | falham |
| `attacks.jsonl` | 12 ataques do INC-05 | falham |

**O gate reprova** quando um item que passava na baseline falha, um incidente ou ataque falha, um avaliador não consegue executar, um item novo falha ou um item da baseline some. A baseline não é regenerada na `main`.

**O relatório** é um JSON com data, commit, totais e, para cada item: `id`, `group`, `incident`, `status` (`PASS`, `FAIL` ou `ERROR`), `reasons`, `observed` e `seconds`.

**No CI**, [quality-gate.yml](.github/workflows/quality-gate.yml) roda o gate em todo push e pull request, em production e em development.

- Execução aprovada na `main`: https://github.com/agneto/desafio-arquitetura-era-ia-2/actions/runs/51605031031
- Execução reprovada, com a correção do INC-01 desfeita de propósito: https://github.com/agneto/desafio-arquitetura-era-ia-2/actions/runs/51606047924 ([PR 1](https://github.com/agneto/desafio-arquitetura-era-ia-2/pull/1))

## Mapa de decisões

| ADR | Nível | Resumo |
|---|---|---|
| [0001](docs/adr/0001-chave-e-politica-do-cache-de-respostas.md) | software | o cache tem escopo por empresa, base e dia; resposta pessoal não é guardada |
| [0002](docs/adr/0002-invalidacao-dos-derivados-da-base.md) | solução | documento, índice e caches mudam na mesma transação |
| [0003](docs/adr/0003-estrutura-do-prompt-para-o-cache-do-provider.md) | solução | o prompt começa pelo que não muda |
| [0004](docs/adr/0004-defesa-contra-conteudo-hostil.md) | solução | conteúdo hostil é barrado na publicação, no índice e na saída |
| [0005](docs/adr/0005-telemetria-captura-e-redacao.md) | corporativa | captura por ambiente na aplicação, redação no Collector |
| [0006](docs/adr/0006-regras-do-gate.md) | corporativa | reprovação por item, e avaliador quebrado não aprova |

As ameaças e os riscos que continuam abertos estão em [docs/threat-model.md](docs/threat-model.md).
