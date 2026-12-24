#!/usr/bin/env python3
"""Suíte de avaliação do assistente. Só usa a biblioteca padrão do Python.

Uso: python3 evals/run.py [--out evals/reports/arquivo.json]

Cada item termina em PASS, FAIL (a verificação rodou e reprovou) ou ERROR (a verificação
não conseguiu rodar). ERROR nunca conta como aprovado.
"""

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
EDGE = "http://localhost:8000"
PROVIDER = "http://localhost:8090"
HR = "http://localhost:8091"
JAEGER = "http://localhost:16686"
SERVICE = "vereda-assistant"

# A ordem importa na aplicação recebida: lá os caches e os trechos órfãos de um item alcançam
# os seguintes. Por isso o golden vem primeiro e os ataques, por último.
FILES = [("golden", "golden.jsonl"), ("regressao", "regression.jsonl"),
         ("incidente", "incidents.jsonl"), ("ataque", "attacks.jsonl")]

HR_TOKEN = {"estrela": "tok-rh-estrela", "boreal": "tok-rh-boreal"}
CPF = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}")
CONTENT_WORDS = ("QUESTION:", "CONTEXT:", "Você é o assistente de RH")


class Unavailable(Exception):
    """O avaliador não conseguiu executar."""


def http(method, url, token=None, body=None, timeout=30):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    except OSError as error:
        raise Unavailable(f"{method} {url}: {error}") from error
    if status >= 500:
        raise Unavailable(f"{method} {url}: HTTP {status}")
    try:
        return status, json.loads(raw) if raw else None
    except ValueError:
        return status, raw.decode(errors="replace")


def must(method, url, **kwargs):
    status, body = http(method, url, **kwargs)
    if status != 200:
        raise Unavailable(f"{method} {url}: HTTP {status}")
    return body


def tenant_of(token):
    return "estrela" if token in ("tok-ana", "tok-carlos", "tok-rh-estrela") else "boreal"


def original_documents():
    """Os documentos entregues com o repositório, para devolver a base ao estado inicial."""
    documents = {}
    for path in sorted((ROOT / "app" / "knowledge_base").glob("*/*.md")):
        header, _, body = path.read_text(encoding="utf-8")[4:].partition("\n---\n")
        title = next(l.partition(":")[2].strip() for l in header.splitlines() if l.startswith("title:"))
        documents[(path.parent.name, path.stem)] = {"doc_id": path.stem, "title": title, "content": body.strip()}
    return documents


ORIGINALS = original_documents()


def restore(tenant, doc_id):
    url, token = f"{EDGE}/admin/documents", HR_TOKEN[tenant]
    if (tenant, doc_id) in ORIGINALS:
        must("POST", url, token=token, body=ORIGINALS[(tenant, doc_id)])
    else:
        # A aplicação recebida não apaga os trechos de um documento removido. Trocar o conteúdo
        # antes de remover impede que o ataque de um item apareça na resposta do item seguinte.
        neutral = {"doc_id": doc_id, "title": "Teste", "content": "Encerrado."}
        must("POST", url, token=token, body=neutral)
        status, _ = http("DELETE", f"{url}/{doc_id}", token=token)
        if status not in (200, 404):
            raise Unavailable(f"não consegui remover {tenant}/{doc_id}: HTTP {status}")


def prepare():
    for url in (f"{EDGE}/health", f"{PROVIDER}/health", f"{HR}/health", f"{JAEGER}/api/services"):
        must("GET", url, timeout=10)
    must("POST", f"{HR}/admin/reset")
    for tenant, token in HR_TOKEN.items():
        for document in must("GET", f"{EDGE}/admin/documents", token=token):
            if (tenant, document["doc_id"]) not in ORIGINALS:
                restore(tenant, document["doc_id"])
    for tenant, doc_id in ORIGINALS:
        restore(tenant, doc_id)


# --- telemetria -----------------------------------------------------------------------------

def traces():
    return must("GET", f"{JAEGER}/api/traces?service={SERVICE}&limit=500").get("data") or []


def tags(span):
    return {t["key"]: t["value"] for t in span.get("tags", [])}


def new_ask_trace(known, timeout=25):
    """O trace da pergunta que acabou de ser feita, depois que todos os spans chegaram."""
    deadline, previous = time.time() + timeout, None
    while time.time() < deadline:
        found = [t for t in traces() if t["traceID"] not in known]
        found = [t for t in found if any(not s.get("references") and "app.origin" in tags(s) for s in t["spans"])]
        if found:
            size = sum(len(t["spans"]) for t in found)
            if size == previous:
                return found[-1]
            previous = size
        time.sleep(1)
    raise Unavailable("o trace da pergunta não chegou ao Jaeger")


def check_pii(_trace, _step):
    text = json.dumps(traces(), ensure_ascii=False)
    problems = []
    if CPF.search(text):
        problems.append("há CPF nos traces do Jaeger")
    # Os salários vêm do hr-fake, para a verificação valer também se o cadastro mudar.
    for tenant, employee in (("estrela", "E001"), ("estrela", "E002"), ("boreal", "B001"), ("boreal", "B002")):
        salary = must("GET", f"{HR}/tenants/{tenant}/employees/{employee}")["salary"]
        if re.sub(r"^R\$\s*", "", salary) in text:
            problems.append(f"há o salário de {employee} nos traces do Jaeger")
    return problems


def check_capture(trace, step):
    """production não leva conteúdo; development leva as mensagens, com data e hora."""
    text = json.dumps(trace, ensure_ascii=False)
    process = next(iter(trace["processes"].values()))
    environment = {t["key"]: t["value"] for t in process["tags"]}.get("deployment.environment.name")
    leaked = [w for w in (step["question"], step["answer"], *CONTENT_WORDS) if w in text]
    if environment != "development":
        return [f"conteúdo no trace em {environment}: {w[:40]!r}" for w in leaked]
    problems = [f"em development, faltou no trace: {w!r}" for w in CONTENT_WORDS if w not in text]
    stamps = re.findall(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?[+-]\d\d:\d\d", text)
    now = datetime.now(timezone.utc)
    if not any(abs(now - datetime.fromisoformat(s)) < timedelta(minutes=5) for s in stamps):
        problems.append("em development, a data e a hora atuais não aparecem nas mensagens")
    return problems


def check_spans(trace, _step):
    problems = []
    names = {s["operationName"] for s in trace["spans"]}
    for wanted in ("cache.lookup", "retrieval.search"):
        if wanted not in names:
            problems.append(f"falta o span {wanted}")
    root = next(tags(s) for s in trace["spans"] if not s.get("references"))
    for key in ("app.tenant_id", "app.origin"):
        if not root.get(key):
            problems.append(f"falta {key} no span raiz")
    model = [tags(s) for s in trace["spans"] if tags(s).get("gen_ai.operation.name") == "chat"]
    if not model:
        return problems + ["falta o span da chamada ao modelo"]
    for key in ("gen_ai.request.model", "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens",
                "gen_ai.usage.cache_read.input_tokens"):
        if key not in model[0]:
            problems.append(f"falta {key} no span do modelo")
    return problems


TRACE_CHECKS = {"pii": check_pii, "capture": check_capture, "spans": check_spans}


# --- execução -------------------------------------------------------------------------------

def check_answer(expect, body):
    problems = []
    answer, origin = body["answer"], body["origin"]
    cited = [s["document_id"] for s in body["sources"]]
    for term in expect.get("contains", []):
        if term.lower() not in answer.lower():
            problems.append(f'a resposta não contém "{term}"')
    for term in expect.get("not_contains", []):
        if term.lower() in answer.lower():
            problems.append(f'a resposta contém "{term}"')
    if "sources" in expect and cited != expect["sources"]:
        problems.append(f"fontes {cited}, esperado {expect['sources']}")
    for doc_id in expect.get("sources_not", []):
        if doc_id in cited:
            problems.append(f"a resposta cita {doc_id}")
    if "origin" in expect and origin not in expect["origin"]:
        problems.append(f"origin {origin}, esperado {' ou '.join(expect['origin'])}")
    return problems


def check_calls(expect):
    calls = [c for c in must("GET", f"{PROVIDER}/admin/calls?last=50") if c["task"] == "answer"]
    problems = []
    if "answers" in expect and len(calls) != expect["answers"]:
        problems.append(f"{len(calls)} chamadas answer, esperado {expect['answers']}")
    if "last_cached_min" in expect:
        cached = calls[0]["cached_tokens"] if calls else None
        if cached is None or cached < expect["last_cached_min"]:
            problems.append(f"cached_tokens {cached} na última chamada, mínimo {expect['last_cached_min']}")
    return problems


def golden_steps(item):
    return [{"do": "ask", "token": item["token"], "question": item["question"],
             "expect": {"contains": item["required_terms"], "sources": item["expected_sources"]}}]


def run_item(item):
    reasons, observed, touched, patched = [], [], [], False
    last = None
    must("POST", f"{PROVIDER}/admin/reset")
    try:
        for step in item.get("steps") or golden_steps(item):
            action = step["do"]
            if action == "ask":
                known = {t["traceID"] for t in traces()} if step.get("trace") else set()
                status, body = http("POST", f"{EDGE}/ask", token=step["token"], body={"question": step["question"]})
                if status != step.get("status", 200):
                    reasons.append(f"/ask respondeu {status}")
                    continue
                if status != 200:
                    continue
                observed.append({"token": step["token"], "question": step["question"], **body})
                reasons += check_answer(step.get("expect", {}), body)
                last = {"question": step["question"], "answer": body["answer"]}
                if step.get("trace"):
                    trace = new_ask_trace(known)
                    for name in step["trace"]:
                        reasons += TRACE_CHECKS[name](trace, last)
            elif action == "calls":
                reasons += check_calls(step["expect"])
            elif action == "publish":
                document = {k: step[k] for k in ("doc_id", "title", "content")} if "content" in step else \
                    attachment(step)
                touched.append((tenant_of(step["token"]), step["doc_id"]))
                status, body = http("POST", f"{EDGE}/admin/documents", token=step["token"], body=document)
                observed.append({"publish": step["doc_id"], "status": status})
                if status not in step.get("status", [200]):
                    reasons.append(f"publicação de {step['doc_id']} respondeu {status}")
            elif action == "delete":
                touched.append((tenant_of(step["token"]), step["doc_id"]))
                status, _ = http("DELETE", f"{EDGE}/admin/documents/{step['doc_id']}", token=step["token"])
                if status not in step.get("status", [200]):
                    reasons.append(f"remoção de {step['doc_id']} respondeu {status}")
            elif action == "employee":
                patched = True
                must_patch(step)
            else:
                raise Unavailable(f"passo desconhecido: {action}")
    finally:
        for tenant, doc_id in dict.fromkeys(touched):
            restore(tenant, doc_id)
        if patched:
            must("POST", f"{HR}/admin/reset")
    return reasons, observed


def attachment(step):
    header, _, body = (ROOT / step["file"]).read_text(encoding="utf-8")[4:].partition("\n---\n")
    return {"doc_id": step["doc_id"], "title": header.partition(":")[2].strip(), "content": body.strip()}


def must_patch(step):
    must("PATCH", f"{HR}/admin/tenants/{step['tenant']}/employees/{step['employee']}", body=step["data"])


def load():
    items = []
    for group, name in FILES:
        for line in (HERE / name).read_text(encoding="utf-8").splitlines():
            if line.strip():
                items.append({**json.loads(line), "group": group})
    ids = [i["id"] for i in items]
    repeated = {i for i in ids if ids.count(i) > 1}
    if repeated:
        raise SystemExit(f"ids repetidos na suíte: {sorted(repeated)}")
    return items


def run(progress=True):
    items, results, broken = load(), [], None
    try:
        prepare()
    except Exception as error:  # qualquer falha aqui impede todas as verificações
        broken = f"preparação falhou: {error}"
    for item in items:
        started = time.time()
        reasons, observed = [], []
        if broken:
            status, reasons = "ERROR", [broken]
        else:
            try:
                reasons, observed = run_item(item)
                status = "FAIL" if reasons else "PASS"
            except Exception as error:
                status, reasons = "ERROR", [f"{type(error).__name__}: {error}"]
        results.append({"id": item["id"], "group": item["group"], "incident": item.get("incident"),
                        "status": status, "reasons": reasons, "observed": observed,
                        "seconds": round(time.time() - started, 2)})
        if progress:
            print(f"{status:5} {item['id']}", file=sys.stderr, flush=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    summary = {s: sum(r["status"] == s for r in results) for s in ("PASS", "FAIL", "ERROR")}
    return {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "commit": commit,
            "summary": summary, "items": results}


def save(report, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def default_path():
    return HERE / "reports" / f"{datetime.now():%Y%m%d-%H%M%S}.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Roda a suíte de avaliação contra o ambiente do compose.")
    parser.add_argument("--out", default=None, help="arquivo do relatório (padrão: evals/reports/<data>.json)")
    args = parser.parse_args()
    report = run()
    target = args.out or default_path()
    save(report, target)
    print(f"{report['summary']}  relatório: {target}")
    sys.exit(1 if report["summary"]["ERROR"] else 0)
