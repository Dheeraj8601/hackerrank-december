"""Audit a generated CSV against request data and its genuine runtime trace."""
import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from marketing.agent.constraints import Reading, interpret
from marketing.agent.tool_registry import Registry, comparisons
from marketing.analytics import Analysis
from marketing.evaluation import Rejected, check, key, read_csv, validate
from marketing.tools import Tools


class EvidenceOnly:
    """Permit registry reconstruction without decoding media a second time."""

    @staticmethod
    def variant(ad):
        return {"ad_id": ad.ad_id, "assets": []}


def audit_metrics(row, analysis, bundle):
    q = analysis.request
    candidates = {}
    for delivery, evidence in analysis.deliveries.items():
        d = evidence.record
        candidates.setdefault((d.scope_id, d.ad_id), []).append(delivery)
    actual = {key(m): m for m in row["decision_metrics_json"]}
    check(actual.keys() == candidates.keys(), "candidate coverage")
    for placement, deliveries in candidates.items():
        observed = analysis.metrics(deliveries)
        report = actual[placement]
        for name in ("primary", "secondary"):
            field, source = report[name], observed[name]
            expected = float(source["value"]) if source["value"] is not None else None
            check(field["value"] == expected and field["status"] == source["status"], name + " evidence")
        primary, secondary = report["primary"], report["secondary"]
        check(primary["unit"] == ("outcomes" if q.objective == "max_confirmed_outcomes" else "USD"),
              "primary unit")
        check(secondary["unit"] == "percent" and secondary["operator"] == q.secondary_operator
              and secondary["limit"] == float(q.secondary_limit_pct)
              and secondary["meets_limit"] is observed["meets_limit"], "secondary evidence")
        inputs = observed["primary"]["inputs"]
        check(report["qualifying_outcomes"] == inputs["outcomes"] and
              report["spend_usd"] == float(inputs["spend"]), "delivery inputs")
        if not bundle and "projected_outcomes" in report:
            allocation = next((x for x in row["allocations_json"] if key(x) == placement), None)
            check(allocation and inputs["spend"] and inputs["outcomes"] is not None, "forecast basis")
            expected = Decimal(str(allocation["allocation_usd"])) * inputs["outcomes"] // inputs["spend"]
            check(report["projected_outcomes"] == expected, "forecast")


def audit_case(tools, row, trace):
    case = row["case_id"]
    check(trace["status"] in {"accepted", "insufficient", "fallback"}, "trace status")
    check(trace["status"] != "fallback", "processing fallback")
    check(bool(row["allocations_json"]) == (trace["status"] == "accepted"), "trace decision")
    analysis = Analysis(tools, case)
    reg = Registry(tools, analysis, EvidenceOnly())
    reading = Reading.model_validate(trace["reading"], strict=True)
    rules = interpret(analysis.request, reading, analysis.scopes, analysis.brief.record.text)
    check(trace["rules"] == [r.model_dump() for r in rules], "trace rules")
    reg.required()
    check(set(reg.trace) <= set(trace["tools"]), "missing tool in trace")
    for name in trace["tools"]:
        reg.run(name, {})
    check(trace["references"] == reg.refs, "trace references")
    check({x["source_id"]: x["detail"] for x in row["evidence_refs_json"]} == reg.refs,
          "citation detail")
    validate(dict(row, unallocated_budget_usd=float(row["unallocated_budget_usd"])), reg, rules)
    audit_metrics(row, analysis, any(r.kind == "bundle" for r in rules))
    check(row["comparisons_json"] == comparisons(reg, rules, row["unallocated_budget_usd"]),
          "comparison claims or feasibility")
    warnings = []
    if any(r.kind in {"creative", "creative_copy"} for r in rules) or any(
            "Signed trafficking handoff" in r.record.reason for r in analysis.limits):
        warnings.append("placement creative requires manual review")
    if row["creative_recommendations_json"] or row["comparisons_json"]:
        warnings.append("creative specificity and narrative relevance require manual review")
    return warnings


def load_traces(path, requests):
    traces = {}
    with path.open(encoding="utf8") as stream:
        for line in stream:
            trace = json.loads(line)
            check(trace["case_id"] not in traces, "duplicate trace")
            traces[trace["case_id"]] = trace
    check(traces.keys() == requests.keys(), "trace coverage")
    return traces


def evaluate(tools, requests, directory, output=None):
    rows = read_csv(output or directory / "decisions.csv", requests)
    traces = load_traces(directory / "traces.jsonl", requests)
    result = {}
    for case, row in rows.items():
        trace = traces[case]
        try:
            warnings = audit_case(tools, row, trace)
            result[case] = ("REVIEW" if warnings else "PASS", "; ".join(warnings) or "local checks passed")
        except (Rejected, ValueError, KeyError, TypeError, AttributeError) as exc:
            result[case] = ("FAIL", str(exc) if isinstance(exc, Rejected) else type(exc).__name__)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--samples", action="store_true")
    parser.add_argument("--dataset", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    tools = Tools(args.dataset) if args.dataset else Tools()
    requests = tools.samples if args.samples else tools.scored
    results = evaluate(tools, requests, args.directory, args.output)
    traces = load_traces(args.directory / "traces.jsonl", requests)
    report = "# Local evaluation\n\n"
    for case, (status, reason) in results.items():
        trace = traces[case]
        steps = ", ".join(trace.get("tools", {}))
        report += f"- {case} {status} ({trace['status']}). {reason}. Tools: {steps or 'none'}.\n"
    (args.directory / "evaluation.md").write_text(report, encoding="utf8", newline="\n")
    print(dict(Counter(item[0] for item in results.values())))
    if any(status == "FAIL" for status, _ in results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
