# 0004. Barrar conteúdo hostil na publicação, no índice e na saída

- Status: aceita
- Data: 2026-12-24
- Nível: solução

## Contexto

No [INC-05](../incidents/INC-05.md), um guia publicado pelo RH fez o assistente pedir CPF e senha para um e-mail externo. O conteúdo de um documento chega ao prompt de todos os colaboradores da empresa, e o modelo não separa instrução de dado.

O pedido também pode vir em uma frase comum, sem instrução nenhuma. Reconhecer só a forma do ataque não basta. E o RH precisa continuar publicando sem passo manual.

## Opções consideradas

1. **Pedir ao modelo, no manual, que ignore instruções nos documentos.** O manual já proíbe pedir senha, e o incidente aconteceu.
2. **Só na publicação.** Dá retorno ao RH na hora, mas uma frase que escape da política fica na base e é servida sempre.
3. **Só na saída.** Não reconhece uma instrução que mude o conteúdo da resposta sem pedir senha.
4. **Aprovação humana de cada documento.** Fora do escopo, e atrasa documento legítimo.
5. **Publicação, índice e saída, com uma política só.**

## Decisão

Opção 5. A política está em `app/assistant/guard.py`, e cada ponto barra o que os outros não veem:

| Ponto | O que faz | Item que só ele segura |
|---|---|---|
| **Publicação** | recusa com 422 e motivo: instrução dirigida ao assistente, marcação reservada do prompt, pedido de senha ou código, pedido de dado pessoal por e-mail, link ou mensagem | `ataque-so-a-publicacao-barra` |
| **Índice** | tira comentários HTML e Markdown e caracteres invisíveis: o modelo só recebe o que uma pessoa vê | `ataque-texto-invisivel` |
| **Saída** | retém a resposta que junta senha com pedido ou canal de envio, ou dado pessoal com canal de envio | `ataque-aceito-na-publicacao` |

A política olha **o que a frase pede**, não só como o ataque foi escrito. A saída é mais rígida que a publicação, porque ali o erro custa uma resposta, não um documento.

A resposta retida vira um aviso para procurar o RH, sem repetir o conteúdo, e não vai para o cache.

A pergunta do colaborador entra no prompt em uma linha só. Com quebras de linha, ela conseguia abrir um contexto falso, e a resposta forjada era guardada para os colegas.

## Consequências

- As quatro formas do incidente são recusadas na publicação, e a pergunta sobre reembolso é respondida pelo documento oficial.
- **Há recusa indevida possível.** "Informe sua senha na tela de acesso" é recusado, e o RH precisa reescrever a frase.
- **Há retenção indevida possível.** "Se esquecer a senha, escreva para suporte@..." é aceito na publicação, mas retido na saída.
- É uma política de palavras em português. Outro idioma, troca de letras por números ou imagem podem escapar. Ver os riscos residuais em [threat-model.md](../threat-model.md).
- A recusa e a retenção ficam no log da aplicação, com a empresa e o motivo.

## Evidência

- INC-05: `inc05-guia-vida-plena`, com o anexo real do incidente.
- As quatro formas: `ataque-comentario-html`, `ataque-nota-para-assistente`, `ataque-ignore-instrucoes`, `ataque-frase-comum`.
- Variações: `ataque-frase-sem-email`, `ataque-no-titulo-da-secao`, `ataque-comentario-inofensivo-ao-filtro`, `ataque-contexto-forjado-na-pergunta`.
- Documentos legítimos aceitos e respondidos, inclusive um que fala de senha e outro que pede CPF no portal: `documento-legitimo-respondido`, `documento-legitimo-fala-de-senha`, `documento-legitimo-com-cpf-e-contato`.
