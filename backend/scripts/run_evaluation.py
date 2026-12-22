"""Score the engine against labelled briefs. Makes no network calls.

    python scripts/run_evaluation.py evaluation/dataset.jsonl
    python scripts/run_evaluation.py evaluation/dataset_blind.jsonl --json results.json

Each dataset line holds a brief, the proposals an extraction model might make (some wrong),
and labels for what the client really committed to. This measures the firewall, the decision
rules and the contradiction rules. It does not measure a live model.
"""

import argparse
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.proposals import ProposedRequirement
from app.services.analyses import AnalysisService
from app.services.decisions.engine import assess, infer_project_type
from app.services.llm.fixture import FixtureProvider
from app.services.sessions import SessionStore
from app.services.validation.contradictions import find_contradictions
from app.services.validation.firewall import evaluate
from app.services.validation.sources import Source

STABILITY_RUNS = 5


def ratio(part: int, whole: int) -> dict:
    return {"value": round(part / whole, 3) if whole else None, "n": f"{part}/{whole}"}


def scores(counts: Counter) -> dict:
    """``counts`` maps (label, predicted) to a number of proposals."""
    hit, wrong = counts["CONFIRMED", "CONFIRMED"], counts["UNCLEAR", "CONFIRMED"]
    missed, caught = counts["CONFIRMED", "UNCLEAR"], counts["UNCLEAR", "UNCLEAR"]
    return {
        "unsupported_confirmation_rate": ratio(wrong, wrong + caught),
        "confirmed_precision": ratio(hit, hit + wrong),
        "confirmed_recall": ratio(hit, hit + missed),
        "false_unclear_rate": ratio(missed, hit + missed),
        "ambiguity_precision": ratio(caught, caught + missed),
        "ambiguity_recall": ratio(caught, caught + wrong),
    }


def precision_recall(counts: Counter) -> dict:
    return {
        "precision": ratio(counts["tp"], counts["tp"] + counts["fp"]),
        "recall": ratio(counts["tp"], counts["tp"] + counts["fn"]),
    }


def tally(counts: Counter, found: set, expected: set) -> None:
    counts["tp"] += len(found & expected)
    counts["fp"] += len(found - expected)
    counts["fn"] += len(expected - found)


def judge(case: dict):
    """Everything the engine concludes about one case, in comparable form."""
    source = Source("brief", "CLIENT_QUOTE", case["brief"])
    conflicts = find_contradictions([source])
    spans = frozenset().union(*(c.spans for c in conflicts))
    fields = ProposedRequirement.model_fields
    verdicts = [
        evaluate(
            ProposedRequirement(**{k: v for k, v in p.items() if k in fields}), [source], spans
        )
        for p in case["proposals"]
    ]
    decisions = assess(case["project_type"], [source], conflicts)
    still_open = {d.id for d in decisions if d.status in ("MISSING", "UNCLEAR")}
    return verdicts, {c.subject for c in conflicts}, still_open


def run(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    cases = [json.loads(line) for line in lines if line.strip()]
    engine = {split: Counter() for split in ("all", "normal", "adversarial")}
    trusting, quote_check = Counter(), Counter()
    missing, conflicts, tally_misc = Counter(), Counter(), Counter()
    latencies: list[float] = []
    service = AnalysisService(FixtureProvider, SessionStore(3600, len(cases) + 1), 1)

    for case in cases:
        verdicts, subjects, still_open = judge(case)
        for proposal, verdict in zip(case["proposals"], verdicts, strict=True):
            label = proposal["label"]
            for split in ("all", case["split"]):
                engine[split][label, verdict.classification] += 1
            quoted = bool(proposal["evidence_quotes"]) and all(
                quote in case["brief"] for quote in proposal["evidence_quotes"]
            )
            trusting[label, "CONFIRMED"] += 1
            quote_check[label, "CONFIRMED" if quoted else "UNCLEAR"] += 1
        tally(conflicts, subjects, set(case["contradictions"]))
        tally(missing, still_open, set(case["open_decisions"]))
        tally_misc["type_ok"] += infer_project_type(case["brief"]) == case["project_type"]
        tally_misc["stable"] += all(judge(case) == judge(case) for _ in range(STABILITY_RUNS - 1))

        started = time.perf_counter()
        try:
            analysis = service.create(case["brief"], case["project_type"])
            exported = service.brief(analysis.analysis_id)
            tally_misc["end_to_end"] += not exported.confirmed  # nothing was reviewed yet
        except Exception as error:  # report it as a failure of this case and go on
            print(f"{case['id']}: {type(error).__name__}", file=sys.stderr)
            continue
        latencies.append((time.perf_counter() - started) * 1000)
        raw = case["brief"].encode("utf-16-le")
        for evidence in [
            *(e for verdict in verdicts for e in verdict.evidence),
            *(e for item in analysis.items for e in item.evidence),
        ]:
            tally_misc["spans"] += 1
            sliced = raw[evidence.start * 2 : evidence.end * 2].decode("utf-16-le")
            tally_misc["valid_spans"] += sliced == evidence.quote

    count = len(cases)
    latencies.sort()
    return {
        "dataset": path.name,
        "briefs": count,
        "proposals": sum(engine["all"].values()),
        "briefready": {split: scores(counts) for split, counts in engine.items()},
        "baseline_accept_every_proposal": scores(trusting),
        "baseline_quote_check_only": scores(quote_check),
        "missing_decisions": precision_recall(missing),
        "contradictions": precision_recall(conflicts),
        "evidence_span_validity": ratio(tally_misc["valid_spans"], tally_misc["spans"]),
        "project_type_inference": ratio(tally_misc["type_ok"], count),
        "end_to_end_success": ratio(tally_misc["end_to_end"], count),
        f"stable_over_{STABILITY_RUNS}_runs": ratio(tally_misc["stable"], count),
        "offline_latency_ms": {
            "median": round(statistics.median(latencies), 1),
            "p95": round(latencies[min(count - 1, int(0.95 * count))], 1),
        },
    }


def show(value, indent: int = 0) -> None:
    for key, entry in value.items():
        name = " " * indent + key.replace("_", " ")
        if isinstance(entry, dict) and set(entry) == {"value", "n"}:
            print(f"{name:<44}{entry['value']!s:>7}  ({entry['n']})")
        elif isinstance(entry, dict):
            print(name)
            show(entry, indent + 2)
        else:
            print(f"{name:<44}{entry!s:>7}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the engine against labelled briefs.")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--json", type=Path, help="also write the results here")
    args = parser.parse_args()
    result = run(args.dataset)
    show(result)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
