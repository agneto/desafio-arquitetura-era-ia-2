import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException

from . import cache, db, guard, hr, knowledge, llm, retrieval, telemetry
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("assistant")

WITHHELD = "Não posso repassar o que encontrei sobre isso. Procure o RH da sua empresa pelos canais oficiais."


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question

    # A resposta pessoal depende de quem pergunta e de um dado que muda no sistema de RH:
    # não é lida do cache nem gravada nele.
    personal = hr.is_personal(question)

    with telemetry.span("ask", {"app.tenant_id": tenant_id, "app.employee_id": x_employee_id or "",
                                "app.personal": personal}) as span:
        telemetry.content(span, "app.question", question)
        cache_scope = cache.scope(tenant_id)

        cached = lookup("exact", personal, lambda: cache.get_exact(cache_scope, question))
        if cached is not None:
            return finish(span, cached, "exact_cache")

        embedding = llm.embed([question])[0]
        semantic = lookup("semantic", personal, lambda: cache.get_semantic(cache_scope, embedding))
        if semantic is not None:
            response, similarity = semantic
            span.set_attribute("app.semantic_similarity", similarity)
            return finish(span, response, "semantic_cache")

        employee = None
        if x_employee_id and personal:
            with telemetry.span("hr.lookup"):
                employee = hr.get_employee(tenant_id, x_employee_id)
        with telemetry.span("retrieval.search") as step:
            chunks = retrieval.search(tenant_id, embedding)
            step.set_attribute("app.retrieval.document_ids", ",".join(dict.fromkeys(c["doc_id"] for c in chunks)))
            step.set_attribute("app.retrieval.chunks", len(chunks))
        text, _ = llm.chat(build_messages(tenant_id, question, chunks, employee))
        answer, cited = parse_model_output(text)

        allowed = guard.answer_allowed(answer)
        span.set_attribute("app.answer_withheld", not allowed)
        if not allowed:
            log.warning("resposta retida pela política de conteúdo tenant=%s fontes=%s", tenant_id, cited)
            return finish(span, {"answer": WITHHELD, "sources": []}, "model")

        titles = {c["doc_id"]: c["title"] for c in chunks}
        sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
                   if doc_id in titles]
        response = {"answer": answer, "sources": sources}
        if not personal:
            cache.put_exact(tenant_id, cache_scope, question, response)
            cache.put_semantic(tenant_id, cache_scope, question, embedding, response)
        return finish(span, response, "model")


def lookup(layer: str, personal: bool, read):
    with telemetry.span("cache.lookup", {"app.cache.layer": layer}) as step:
        found = None if personal else read()
        step.set_attribute("app.cache.result", "bypass" if personal else "miss" if found is None else "hit")
        return found


def finish(span, response: dict, origin: str) -> dict:
    span.set_attribute("app.origin", origin)
    telemetry.content(span, "app.answer", response["answer"])
    return {**response, "origin": origin}


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    reason = guard.review(body.title, body.content)
    if reason:
        log.warning("documento recusado tenant=%s doc_id=%s motivo=%s", tenant_id, body.doc_id, reason)
        raise HTTPException(status_code=422, detail=reason)
    return {"doc_id": body.doc_id, "reindex": knowledge.publish(tenant_id, body.doc_id, body.title, body.content)}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    summary = knowledge.revoke(tenant_id, doc_id)
    if summary is None:
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": summary}
