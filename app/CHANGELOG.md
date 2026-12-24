# Changelog do assistente

## 2026-12-24
- INC-01 e INC-02: os caches passam a ter escopo por empresa, revisão da base e dia. Resposta a pergunta pessoal não é guardada.
- INC-03: remover ou alterar um documento atualiza o índice e descarta as respostas guardadas da empresa.
- INC-04: a data e a hora saem do início das instruções e vão para depois da parte fixa do prompt.
- INC-05: a publicação recusa com 422 documentos que instruem o assistente ou pedem senha e dados pessoais. A resposta é conferida antes da entrega.
- INC-06: um span por etapa, conteúdo só em development, e envio pelo OpenTelemetry Collector.

## 2026-08-12
- O assistente passa a receber a data e a hora atuais no início das instruções do modelo. Pedido do produto: responder perguntas que dependem do dia, como prazos de solicitação de férias.

## 2026-07-20
- Cache semântico de respostas no pgvector: perguntas parecidas reaproveitam uma resposta já gerada (similaridade mínima de 0,92). Objetivo: reduzir custo e tempo de resposta.

## 2026-07-01
- Cache exato de respostas: a mesma pergunta não chama o modelo de novo.

## 2026-06-10
- O RH de cada empresa publica e revoga documentos pelo painel (`/admin/documents`), com reindexação automática.

## 2026-05-15
- Traces enviados ao Jaeger com a pergunta, o prompt e a resposta, para facilitar o atendimento do suporte.

## 2026-05-02
- Lançamento do assistente para as duas primeiras empresas clientes: Padaria Estrela e Metalúrgica Boreal.
