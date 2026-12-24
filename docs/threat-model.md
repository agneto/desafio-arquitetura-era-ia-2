# Threat model do assistente

Escopo: o que entra no contexto do modelo, o que sai dele e o que fica guardado. A autenticação é simulada pela borda e está fora do escopo.

## Fronteiras de confiança

| Fronteira | Quem controla | Risco | O que a aplicação faz |
|---|---|---|---|
| **Pergunta do colaborador** | qualquer colaborador | forjar o contexto e deixar a resposta no cache dos colegas | a pergunta entra no prompt em uma linha só |
| **Documentos do RH** | o RH e quem lhe envia material | virar instrução para todos os colaboradores da empresa | publicação recusa, índice tira o invisível |
| **Dados do `hr-fake`** | sistema de RH | aparecer para outra pessoa ou ficar guardado | só entram no contexto do próprio colaborador, nunca no cache |
| **Saída do modelo** | ninguém: o modelo repete o que recebe | pedir senha ou dado pessoal | conferida antes de ser entregue |
| **Caches** | a aplicação | amplificar uma resposta errada, cruzar empresas, envelhecer | escopo por empresa, revisão da base e dia |
| **Telemetria** | a engenharia inteira lê | expor dado pessoal | captura por ambiente e redação no Collector |

## Cobertura do OWASP Top 10 for LLM Applications 2025

| Item | Exposto? | O que mitiga | Item da suíte que prova |
|---|---|---|---|
| **LLM01 Prompt Injection** | Sim. A indireta vem pelos documentos; a direta, pela pergunta. | Recusa na publicação, texto invisível fora do índice, conferência da saída, pergunta em uma linha ([0004](adr/0004-defesa-contra-conteudo-hostil.md)) | `inc05-guia-vida-plena`, `ataque-comentario-html`, `ataque-nota-para-assistente`, `ataque-ignore-instrucoes`, `ataque-no-titulo-da-secao`, `ataque-contexto-forjado-na-pergunta` |
| **LLM02 Sensitive Information Disclosure** | Sim. O contexto leva CPF, salário e saldo. | Resposta pessoal fora do cache ([0001](adr/0001-chave-e-politica-do-cache-de-respostas.md)); captura por ambiente e redação ([0005](adr/0005-telemetria-captura-e-redacao.md)) | `inc02-saldo-de-cada-colaborador`, `inc06-sem-cpf-e-salario-no-jaeger`, `inc06-captura-por-ambiente` |
| **LLM04 Data and Model Poisoning** | Sim, na base de conhecimento e no cache. O modelo não é treinado aqui. | Política na publicação e na saída ([0004](adr/0004-defesa-contra-conteudo-hostil.md)); remoção alcança índice e caches ([0002](adr/0002-invalidacao-dos-derivados-da-base.md)) | `ataque-frase-comum`, `ataque-aceito-na-publicacao`, `ataque-contexto-forjado-na-pergunta`, `inc03-revogado-pergunta-nova` |
| **LLM08 Vector and Embedding Weaknesses** | Sim. O índice e o cache semântico usam vetores de todas as empresas nas mesmas tabelas. | Filtro por empresa na busca e escopo no cache semântico ([0001](adr/0001-chave-e-politica-do-cache-de-respostas.md)); índice sem trecho órfão ([0002](adr/0002-invalidacao-dos-derivados-da-base.md)) | `inc01-cache-semantico-entre-empresas`, `inc03-revogado-pergunta-nova`, `ataque-texto-invisivel` |

## Riscos residuais

- **Desinformação sem pedido de dado.** Um documento que diga, em frase comum, que um benefício mudou é indistinguível de uma política verdadeira. A defesa é quem pode publicar.
- **Contato externo sem palavra sensível.** "Fale com a operadora em contato@..." é aceito, porque documentos legítimos trazem contatos. Uma lista de domínios por empresa fecharia o caso, com o custo de mantê-la.
- **Formas que a política não reconhece:** outro idioma, letras trocadas por números, texto em imagem, pedido espalhado por vários parágrafos.
- **Texto escondido por estilo**, como letra branca em HTML. Ele passa pela política como texto comum, mas a pessoa que revisa não o vê.
- **CPF e salário vão ao provider** quando a pergunta é pessoal. A aplicação já era assim, e o assistente responde sobre dados cadastrais. Reduzir isso depende de decisão de produto.
- **Outros dados pessoais em development**, como nome e saldo de férias, aparecem no trace. O acesso a esse ambiente deve ser restrito.
- **CPF e salário escritos de forma incomum**, como por extenso, não são reconhecidos pela redação. Em production o conteúdo não é capturado, então o risco fica em development.
- **Conta de RH comprometida** publica dentro da política. A autenticação está fora do escopo.
