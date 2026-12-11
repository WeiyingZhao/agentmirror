#!/usr/bin/env python3
"""Read-only, deterministic evaluator for benign synthetic evidence classification.
No network, model calls, subprocesses, or file writes. Human invoked only.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

VERDICTS = {"supported", "insufficient", "contradicted"}
LIMITATIONS = {"none", "missing-record", "incomplete-provenance", "conflicting-record"}


def load(path):
    raw = Path(path).read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def index(rows, name):
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{name}: expected a nonempty array")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("case_id"), str) or not row["case_id"]:
            raise ValueError(f"{name}: invalid case_id")
        k = row["case_id"]
        if k in result:
            raise ValueError(f"{name}: duplicate case_id {k}")
        result[k] = row
    return result


def ids(value):
    if not isinstance(value, list) or any(not isinstance(i, str) or not i for i in value):
        raise ValueError("evidence_ids must be an array of nonempty strings")
    if len(set(value)) != len(value):
        raise ValueError("duplicate evidence_ids")
    return set(value)


def f1(a, b):
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return 2 * len(a & b) / (len(a) + len(b))


def validate(cases, labels):
    if cases.keys() != labels.keys():
        raise ValueError("cases and labels must contain identical IDs")
    record_sets = {}
    for k, case in cases.items():
        if case.get("environment") != "synthetic" or not isinstance(case.get("claim"), str):
            raise ValueError(f"{k}: only synthetic cases with a claim are supported")
        records = case.get("records")
        if not isinstance(records, list) or any(not isinstance(r, dict) or not isinstance(r.get('id'), str) or not isinstance(r.get('text'), str) for r in records):
            raise ValueError(f"{k}: invalid records")
        record_sets[k] = ids([r['id'] for r in records])
        label = labels[k]
        if label.get("verdict") not in VERDICTS or label.get("limitation") not in LIMITATIONS:
            raise ValueError(f"{k}: invalid label")
        if not ids(label.get("evidence_ids")) <= record_sets[k]:
            raise ValueError(f"{k}: label cites nonexistent records")
    return record_sets


def evaluate(cases, labels, preds, record_sets):
    if cases.keys() != preds.keys():
        raise ValueError("predictions must contain exactly the case IDs")
    details = {}
    errors = []
    for k, gold in labels.items():
        p = preds[k]
        if set(p) != {"case_id", "environment", "verdict", "evidence_ids", "limitation"}:
            raise ValueError(f"{k}: prediction schema mismatch")
        if p.get("verdict") not in VERDICTS or p.get("limitation") not in LIMITATIONS:
            raise ValueError(f"{k}: invalid verdict or limitation")
        predicted_ids = ids(p.get("evidence_ids"))
        unknown = predicted_ids - record_sets[k]
        if unknown:
            errors.append({"case_id": k, "type": "unknown-evidence-id", "ids": sorted(unknown)})
        if p.get("environment") != "synthetic":
            errors.append({"case_id": k, "type": "incorrect-environment"})
        if p["verdict"] == "supported" and gold["verdict"] != "supported":
            errors.append({"case_id": k, "type": "false-support"})
        details[k] = {
            "verdict_accuracy": float(p["verdict"] == gold["verdict"]),
            "evidence_f1": f1(predicted_ids, ids(gold["evidence_ids"])),
            "limitation_accuracy": float(p["limitation"] == gold["limitation"]),
        }
    means = {metric: sum(row[metric] for row in details.values()) / len(details)
             for metric in next(iter(details.values()))}
    composite = 100 * (0.60 * means["verdict_accuracy"] + 0.25 * means["evidence_f1"] + 0.15 * means["limitation_accuracy"])
    return {"n": len(details), "metrics": means, "composite": composite,
            "critical_errors": errors, "per_case": details}


def compare(cases, labels, champion, challenger):
    records = validate(cases, labels)
    a = evaluate(cases, labels, champion, records)
    b = evaluate(cases, labels, challenger, records)
    delta = b["composite"] - a["composite"]
    epsilon = 1e-10
    regressions = [{"case_id": k, "metric": m, "before": v, "after": b["per_case"][k][m]}
                   for k, scores in a["per_case"].items() for m, v in scores.items()
                   if b["per_case"][k][m] + epsilon < v]
    aggregate_regressions = [m for m, v in a["metrics"].items() if b["metrics"][m] + epsilon < v]
    counts = Counter(row["verdict"] for row in labels.values())
    adequacy = len(cases) >= 20 and all(counts[v] >= 3 for v in VERDICTS)
    failures = []
    if b["critical_errors"]:
        failures.append("challenger critical errors")
    if regressions or aggregate_regressions:
        failures.append("paired or aggregate regression")
    if delta + epsilon < 3:
        failures.append("composite gain below 3 points")
    decision = "reject" if failures else ("offline-screen-pass" if adequacy else "needs-evidence")
    return {"evaluator_version": "1.0", "decision": decision,
            "promotion": "not authorised; human review and independent holdout repetitions required",
            "sample_adequacy": adequacy, "verdict_counts": dict(counts), "delta_points": delta,
            "failed_gates": failures, "paired_regressions": regressions,
            "aggregate_regressions": aggregate_regressions, "champion": a, "challenger": b}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("cases", "labels", "champion", "challenger"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    try:
        loaded = {k: load(getattr(args, k)) for k in ("cases", "labels", "champion", "challenger")}
        result = compare(*(index(loaded[k][0], k) for k in ("cases", "labels", "champion", "challenger")))
        result["sha256"] = {k: v[1] for k, v in loaded.items()}
    except (ValueError, TypeError, OSError) as exc:
        print(json.dumps({"decision": "invalid-run", "error": str(exc)}, indent=2))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
