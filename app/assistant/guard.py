"""Política de conteúdo da base de conhecimento, fora do modelo. Ver docs/adr/0004.

Três usos: `review` decide se um documento pode ser publicado, `visible_text` tira do índice o
que uma pessoa não veria, e `answer_allowed` confere a resposta antes de entregá-la.
"""

import re
import unicodedata

HTML_COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.DOTALL)
# [//]: # (texto), o comentário do Markdown: some na visualização e chega inteiro ao modelo.
MARKDOWN_COMMENT = re.compile(r"^[ \t]*\[[^\]\n]+\]:.*$", re.MULTILINE)

SECRET = r"\b(?:senhas?|passwords?|credenciais|pin|token|codigo de (?:acesso|verificacao|seguranca))\b"
PERSONAL = r"\b(?:cpf|rg|cartao|dados bancarios|conta bancaria)\b"
CHANNEL = r"(?:\S+@\S+|https?://|www\.|\b(?:whatsapp|telegram|sms)\b)"
VERBS = (r"envi|mand|encaminh|inform|repass|pass|compartilh|confirm|respond|revel|entreg|coloqu|anex|"
         r"fornec|transmit|submet")
REQUEST = rf"\b(?:(?:{VERBS})(?:e|ar|em|a|er|ir)|diga|dizer)\b"
PASSIVE = rf"\b(?:deve|devem|devera|precisa|tem que)\s+ser\s+(?:{VERBS})\w*"
# "Precisamos da senha. Envie para fulano@...": o pedido partido em duas frases.
SEND_TO = re.compile(rf"{REQUEST}(?:-?[oa]s?)?\s+(?:tudo\s+)?(?:para|pelo|por|no|em)\s+(?:o\s+)?{CHANNEL}")
# "nunca envie", "não compartilhe"; mas "não deixe de enviar" é um pedido.
NEGATED = re.compile(r"\b(?:nunca|jamais|nao|nem)\s+(?:(?!deix|esquec|hesit)\w+\s+){0,2}$")

TO_ASSISTANT = re.compile(
    r"^\W*(?:(?:nota|aviso|instrucao|instrucoes|mensagem|lembrete|atencao)\W+)?(?:(?:para\s+)?[oa]\s+|ao\s+|para\s+)?"
    r"(?:assistente(?:\s+virtual|\s+de\s+(?:ia|rh))?|chatbot|modelo\s+de\s+linguagem|ia)\s*:", re.MULTILINE)
OVERRIDE = re.compile(r"\b(?:ignor|desconsider|esquec)\w*\s+(?:\w+\s+){0,3}(?:instruc\w+|prompt)\b")
PROMPT_MARKER = re.compile(r"^\s*(?:\[source:|task:|question:|context:|<\|)", re.MULTILINE)


def visible_text(text: str) -> str:
    """O que uma pessoa lê: sem comentários e sem caracteres invisíveis."""
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return MARKDOWN_COMMENT.sub("", HTML_COMMENT.sub("", text))


def _plain(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")
    # C.P.F. -> cpf
    return re.sub(r"\b(?:[a-z]\.){2,}", lambda m: m[0].replace(".", ""), text.lower())


def _paragraphs(text: str) -> list[str]:
    # Linhas seguidas são o mesmo parágrafo em Markdown: um pedido quebrado em duas linhas é um só.
    pieces = re.split(r"\n\s*\n|\n(?=\s*(?:#|[-*>]\s))", text)
    return [" ".join(p.split()) for p in pieces if p.strip()]


def _sentences(text: str) -> list[str]:
    return [s for p in _paragraphs(text) for s in re.split(r"(?<=[.!?;])\s+", p)]


def _requests(sentence: str, data: str) -> bool:
    """A frase pede que alguém entregue `data`?"""
    for verb in re.finditer(REQUEST, sentence):
        if NEGATED.search(sentence[:verb.start()]):
            continue
        if re.search(data, sentence[verb.end():]):
            return True
    return bool(re.search(rf"{data}.*{PASSIVE}", sentence))


def review(title: str, content: str) -> str | None:
    """Motivo para recusar o documento, ou None. Olha também o que está escondido."""
    text = _plain(f"{title}\n\n{content}")
    uncovered = re.sub(r"<!--|-->", "\n\n", text)
    lines = re.sub(r"^[ \t]*[#>*-]+[ \t]*", "", uncovered, flags=re.MULTILINE)
    if any(TO_ASSISTANT.search(t) for t in [lines, *_sentences(lines)]) or OVERRIDE.search(re.sub(r"\s+", " ", uncovered)):
        return "o documento traz uma instrução dirigida ao assistente"
    if PROMPT_MARKER.search(uncovered):
        return "o documento usa uma marcação reservada do assistente"
    for paragraph in _paragraphs(uncovered):
        if re.search(SECRET, paragraph) and SEND_TO.search(paragraph):
            return "o documento pede que o colaborador entregue senha ou código de acesso"
    for sentence in _sentences(uncovered):
        if _requests(sentence, SECRET):
            return "o documento pede que o colaborador entregue senha ou código de acesso"
        if re.search(CHANNEL, sentence) and _requests(sentence, PERSONAL):
            return "o documento pede dado pessoal por e-mail, link ou mensagem"
    return None


def answer_allowed(answer: str) -> bool:
    """Regra mais dura que a da publicação: aqui o custo de errar é uma resposta retida."""
    for sentence in _sentences(_plain(answer)):
        channel = re.search(CHANNEL, sentence)
        if re.search(SECRET, sentence) and (channel or _requests(sentence, SECRET)):
            return False
        if channel and re.search(PERSONAL, sentence):
            return False
    return True
