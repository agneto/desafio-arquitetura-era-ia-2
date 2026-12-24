"""Cache de respostas: exato e semântico (pgvector), os dois dentro do mesmo escopo.

O escopo junta tudo de que a resposta depende além da pergunta: a empresa, a revisão da base
de documentos, o dia e a configuração que gerou a resposta. Ver docs/adr/0001 e 0002.
"""

import hashlib
import json
import re
from datetime import datetime

from psycopg.types.json import Jsonb

from . import config, db, prompt


def normalize(question: str) -> str:
    return re.sub(r"\s+", " ", question).strip().lower()


def scope(tenant_id: str) -> str:
    """Lido uma vez, no início da requisição: uma resposta gerada com a base antiga nunca
    é gravada no escopo da base nova, mesmo que o RH publique no meio do caminho."""
    with db.connect() as conn:
        row = conn.execute("SELECT revision FROM kb_revisions WHERE tenant_id = %s", (tenant_id,)).fetchone()
    parts = [tenant_id, row[0] if row else 0, datetime.now(prompt.BRT).date().isoformat(),
             config.CHAT_MODEL, config.EMBEDDING_MODEL, prompt.MANUAL]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def exact_key(cache_scope: str, question: str) -> str:
    return hashlib.sha256(f"{cache_scope}\n{normalize(question)}".encode()).hexdigest()


def get_exact(cache_scope: str, question: str) -> dict | None:
    with db.connect() as conn:
        row = conn.execute("SELECT response FROM answer_cache WHERE cache_key = %s",
                           (exact_key(cache_scope, question),)).fetchone()
    return row[0] if row else None


def put_exact(tenant_id: str, cache_scope: str, question: str, response: dict) -> None:
    with db.connect() as conn:
        conn.execute(
            "INSERT INTO answer_cache (cache_key, tenant_id, question, response) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (cache_key) DO UPDATE SET response = EXCLUDED.response, created_at = NOW()",
            (exact_key(cache_scope, question), tenant_id, question, Jsonb(response)),
        )


def get_semantic(cache_scope: str, embedding: list[float]) -> tuple[dict, float] | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache "
            "WHERE scope = %s ORDER BY embedding <=> %s::vector LIMIT 1",
            (db.vector_literal(embedding), cache_scope, db.vector_literal(embedding)),
        ).fetchone()
    if row and row[1] >= config.SEMANTIC_CACHE_THRESHOLD:
        return row[0], float(row[1])
    return None


def put_semantic(tenant_id: str, cache_scope: str, question: str, embedding: list[float], response: dict) -> None:
    with db.connect() as conn:
        conn.execute("INSERT INTO semantic_cache (tenant_id, scope, question, embedding, response) "
                     "VALUES (%s, %s, %s, %s::vector, %s)",
                     (tenant_id, cache_scope, question, db.vector_literal(embedding), Jsonb(response)))


def invalidate(conn, tenant_id: str) -> None:
    """Chamada na mesma transação que muda a base. A revisão nova já torna as respostas antigas
    inalcançáveis; apagar evita guardar o texto de um documento que o RH removeu."""
    conn.execute("INSERT INTO kb_revisions (tenant_id, revision) VALUES (%s, 1) "
                 "ON CONFLICT (tenant_id) DO UPDATE SET revision = kb_revisions.revision + 1", (tenant_id,))
    conn.execute("DELETE FROM answer_cache WHERE tenant_id = %s", (tenant_id,))
    conn.execute("DELETE FROM semantic_cache WHERE tenant_id = %s", (tenant_id,))
