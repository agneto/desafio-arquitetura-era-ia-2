# 0005. Capturar conteúdo só em development e redigir no Collector em qualquer ambiente

- Status: aceita
- Data: 2026-12-24
- Nível: corporativa

## Contexto

No [INC-06](../incidents/INC-06.md), CPF e salário de colaboradores estavam nos traces de produção, abertos a toda a engenharia. O suporte precisa ver o que o assistente recebeu, e o DPO precisa que esses dados não se espalhem.

A aplicação exportava direto para o Jaeger, com um span por requisição.

## Opções consideradas

1. **Tirar todo conteúdo dos traces.** Atende ao DPO e impede o suporte de investigar.
2. **Redigir só na aplicação.** Qualquer atributo novo, posto por engano, vaza.
3. **Redigir só no Collector.** Protege CPF e salário, mas a pergunta e a resposta continuariam em produção, com dados que nenhum padrão reconhece.
4. **Decidir a captura na aplicação e redigir no Collector.**

## Decisão

Opção 4, com dois controles independentes:

- **Aplicação: o que capturar.** `APP_ENV` decide, em `telemetry.content`, o único ponto que grava conteúdo. Só `development` captura; qualquer outro valor se comporta como `production`.
- **Collector: o que sai.** `otel/collector.yaml` redige CPF e salário em todo atributo de span e de evento, em qualquer ambiente. Só ele exporta para o Jaeger. Se a redação falhar, o lote é descartado.

Cada etapa tem um span, e a chamada ao modelo segue as GenAI semantic conventions. De uma exceção vai só o tipo, porque a mensagem pode carregar conteúdo.

## Consequências

- Em production, o suporte vê etapas, documentos recuperados, tokens e origem, mas não o texto. Para ver as mensagens, reproduz a pergunta em development.
- O Collector é mais um serviço no caminho. Se cair, os traces se perdem e o assistente continua respondendo.
- Todo valor a partir de R$ 1.000,00 é redigido, mesmo que seja de um benefício, porque um salário solto no texto não tem rótulo.
- Nome e saldo de férias aparecem em development. A política cobre CPF e salário, que são o objeto do incidente.
- O identificador interno do colaborador continua no trace, para localizar uma reclamação.

## Evidência

- INC-06: `inc06-sem-cpf-e-salario-no-jaeger` e `inc06-captura-por-ambiente`. O CI roda os dois em production e em development.
- `docker compose config` mostra a aplicação exportando para `otel-collector:4318`.
- Em development, o trace de uma pergunta pessoal mostra `CPF: [CPF REDIGIDO]` e `Salário: R$ [VALOR REDIGIDO]`.
