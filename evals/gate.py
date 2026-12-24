#!/usr/bin/env python3
"""Gate de qualidade: roda a suíte e compara, item a item, com a baseline da v1.

Uso: python3 evals/gate.py [--report arquivo.json]
  --report compara um relatório já gravado, sem rodar a suíte de novo.

Sai com 0 se aprovado e 1 se reprovado. Regras em docs/adr/0006.
"""

import argparse
import json
import sys
from pathlib import Path

import run

BASELINE = run.HERE / "baselines" / "v1-baseline.json"


def judge(now, before):
    """Devolve o motivo da reprovação, ou None. `before` é None para item novo."""
    status = now["status"]
    if status == "PASS":
        return None
    if status == "ERROR":
        return "o avaliador não conseguiu executar"
    if now["group"] in ("incidente", "ataque"):
        return "incidente ou ataque falhando"
    if before is None:
        return "item novo, precisa passar"
    if before == "PASS":
        return "passava na baseline"
    return None


def compare(report, baseline):
    before = {i["id"]: i["status"] for i in baseline["items"]}
    rejected = 0
    for item in report["items"]:
        old = before.pop(item["id"], None)
        rule = judge(item, old)
        rejected += rule is not None
        label = item["id"] + (f" ({item['incident']})" if item["incident"] else "")
        mark = "PASS" if item["status"] == "PASS" else "FAIL" if rule else "AVISO"
        print(f"{mark:5} {label:62} baseline: {old or 'NOVO':5} agora: {item['status']}")
        if item["status"] != "PASS":
            print(f"      regra: {rule or 'já falhava na baseline e não é incidente nem ataque'}")
            for reason in item["reasons"]:
                print(f"      motivo: {reason}")
    for missing, old in before.items():
        rejected += 1
        print(f"FAIL  {missing:62} baseline: {old:5} agora: AUSENTE\n      motivo: o item sumiu da suíte")
    return rejected


def main():
    parser = argparse.ArgumentParser(description="Gate de qualidade do assistente.")
    parser.add_argument("--report", help="usa um relatório pronto em vez de rodar a suíte")
    args = parser.parse_args()
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    if args.report:
        report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    else:
        report = run.run()
        target = run.default_path()
        run.save(report, target)
        print(f"relatório: {target}\n")
    rejected = compare(report, baseline)
    total = len(report["items"])
    if not total:
        print("gate: REPROVADO (a suíte não rodou nenhum item)")
        return 1
    print(f"\ngate: {'REPROVADO' if rejected else 'APROVADO'} ({rejected} de {total} itens reprovados)")
    return 1 if rejected else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # o próprio gate quebrou: nunca é aprovação
        print(f"gate: REPROVADO (o gate não conseguiu executar: {type(error).__name__}: {error})")
        sys.exit(1)
