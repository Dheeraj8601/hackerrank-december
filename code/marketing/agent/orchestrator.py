import json
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter

from ..analytics import Analysis
from ..creative import Inspector
from ..creative.clearance import copy_clearance
from ..evaluation import Rejected, compare_samples, validate, verify_csv, write_csv
from ..optimization import candidates, optimize, signed_options
from .constraints import Explanation, Reading, interpret, value
from .ollama_client import DIGEST, MODEL, ModelError
from .reasoning import explain, select
from .tool_registry import Registry, comparisons


FOCUS = {"cost_per_outcome": "efficiency", "net_value": "value", "max_confirmed_outcomes": "volume"}
UNITS = {"cost_per_outcome": "USD", "net_value": "USD", "max_confirmed_outcomes": "outcomes"}


def placement(key):
    return dict(ad_variant_id=key[1], scope={"scope_id": key[0]})


def metric_row(q, candidate, amount):
    perf = candidate.metrics
    data = perf["primary"]["inputs"]
    primary = perf["primary"]
    rate = perf["secondary"]
    result = dict(**placement(candidate.key), spend_usd=float(data["spend"]),
                  qualifying_outcomes=data["outcomes"],
                  primary=dict(name=q.objective, unit=UNITS[q.objective], status=primary["status"],
                               value=float(primary["value"]) if primary["value"] is not None else None),
                  secondary=dict(name=q.secondary_metric, unit="percent", status=rate["status"],
                                 value=float(rate["value"]) if rate["value"] is not None else None,
                                 operator=q.secondary_operator, limit=float(q.secondary_limit_pct),
                                 meets_limit=perf["meets_limit"]))
    if amount and candidate.fixed and data["spend"] and data["outcomes"] is not None:
        result["projected_outcomes"] = int(amount * data["outcomes"] // data["spend"])
    return result


def reason(q, plan, options, remaining, explanation):
    if not plan:
        reasons = sorted({r for x in options.values() for r in x.reasons})
        return "Hold funds pending " + (", ".join(reasons[:4]) or "a feasible approved placement") + "."
    focus = FOCUS[q.objective]
    projected = any(options[k].fixed or options[k].metrics["primary"]["status"] == "projected" for k in plan)
    if "fixed booking options" in q.question:
        projected = True
    reason = {"efficiency": "Prioritize lower spend per qualifying outcome",
              "value": "Prioritize positive contribution after media and applicable credits",
              "volume": "Prioritize qualifying volume within the approved spend"}[focus]
    caveat = "Forecasts depend on the signed booking assumptions." if projected else (
        "Historical yields may change on rollout.")
    if explanation and explanation.focus == focus and explanation.caveat == ("projected" if projected else "historical"):
        reason = {"efficiency": "Direct funds to efficient qualifying conversions",
                  "value": "Use the signed unit economics to prioritize positive net value",
                  "volume": "Use qualifying outcomes to compare feasible volume"}[focus]
    balance = " Leave the balance outside unsupported placements." if remaining else ""
    if explanation:
        if explanation.evidence == "secondary" and any(
                x.metrics["meets_limit"] is False for x in options.values()) and "fixed booking options" not in q.question:
            balance += " Exclude placements that missed the secondary threshold."
        if explanation.evidence == "uncertainty" and any(
                x.metrics["quality"] == "limited" for x in options.values()):
            balance += " Recheck uncertain rates as more observations settle."
        if explanation.evidence == "limit" and any(options[k].cap == v for k, v in plan.items()):
            balance += " At least one placement reaches its spending ceiling."
    if "fixed booking options" in q.question:
        facts = "Use the combined signed install and uninstall counts."
    else:
        best = next(iter(plan))
        p = options[best].metrics
        facts = (f"{best[1]} in {best[0]}: {p['primary']['status']} {q.objective} "
                 f"{p['primary']['value']:.2f}, secondary {p['secondary']['value']:.2f}%.")
    return f"{reason} subject to {q.secondary_metric} {q.secondary_operator} {q.secondary_limit_pct}%. {facts} {caveat}{balance}"


def build(reg, rules, client, trace, previous=None):
    a = reg.a
    q = a.request
    reg.required()
    options = candidates(a, rules)
    plan = optimize(q, a.scopes, options, rules)
    remaining = q.budget_usd - sum(plan.values())
    metrics = [metric_row(q, x, plan.get(k)) for k, x in options.items()]
    if value(rules, "bundle") and plan:
        offer = next(o for o in signed_options(q, a.scopes, rules) if {k: p for k,p,*_ in o} == plan)
        for row, k in zip(metrics, options):
            for key, price, count, losses, installs in offer:
                if key == k:
                    row.update(projected_outcomes=count, projected_losses=losses, projected_installs=installs)
    creative = []
    if "creative" in reg.results:
        for ad in sorted({ad for _, ad in plan}):
            proof = [options[key].creative_reference for key in plan
                     if key[1] == ad and options[key].creative_reference]
            if proof:
                creative.append(dict(ad_variant_id=ad, element="approved video cue", reference=" | ".join(proof),
                                     proposed_change="Keep the verified cue, recorded caption and CTA. Use the served bounds where given."))
                continue
            copy = reg.ads[ad].ad_copy
            if copy:
                approved = copy_clearance(value(rules, "creative_copy"), reg.ads[ad])
                creative.append(dict(ad_variant_id=ad, element="copy", reference=approved or copy.splitlines()[0],
                                     proposed_change="Keep the recorded copy as the control. "
                                                     "The delivery measures the whole ad."))
    trace["candidates"] = [dict(key=k, cap=str(x.cap), score=str(x.score), reasons=x.reasons,
                                quality=x.metrics["quality"], deliveries=x.metrics["delivery_ids"],
                                **({"creative_reference": x.creative_reference} if x.creative_reference else {}))
                           for k, x in options.items()]
    summary = dict(allocations=[dict(**placement(k), allocation_usd=float(v)) for k,v in plan.items()],
                   remaining=str(remaining), tools=reg.trace,
                   evidence=[(m["primary"], m["secondary"]["meets_limit"]) for m in metrics[:4]])
    explanation = None
    if previous is not None:
        if previous.get("explanation_status") == "unavailable":
            trace["explanation_status"] = "unavailable"
        elif previous.get("explanation") is not None:
            explanation = Explanation.model_validate(previous["explanation"], strict=True)
    elif client:
        try:
            explanation = explain(client, q, summary)
        except ModelError:
            trace["explanation_status"] = "unavailable"
    trace["explanation"] = explanation.model_dump() if explanation else None
    trace["analysis"] = [dict(comparison_id=x["comparison_id"], supports_review=x["supports_funding"],
                              limitations=x["limitations"]) for x in reg.results.get("experiments", [])]
    row = dict(case_id=q.case_id, allocations_json=summary["allocations"],
               unallocated_budget_usd=float(remaining), decision_metrics_json=metrics,
               creative_recommendations_json=creative, comparisons_json=comparisons(reg, rules, remaining),
               evidence_refs_json=[dict(source_id=k, detail=v) for k,v in reg.refs.items()],
               rationale=reason(q, plan, options, remaining, explanation))
    validate(row, reg, rules)
    return row


def process(tools, q, inspector, client, native=False, *, previous=None):
    began = perf_counter()
    trace = dict(case_id=q.case_id, mode="ollama" if client or previous else "deterministic replay")
    start = len(client.calls) if client else 0
    try:
        reg = Registry(tools, Analysis(tools, q.case_id), inspector)
        trace.update(tools=reg.trace, references=reg.refs, objective=q.objective, campaign=q.campaign_id,
                     client=sorted({ad.brand for ad in reg.ads.values()}))
        if previous is not None:
            if previous["case_id"] != q.case_id:
                raise ValueError("cached reading case mismatch")
            reading = Reading.model_validate(previous["reading"], strict=True)
            for name in reading.tools:
                reg.run(name, {})
        else:
            reading = select(client, q, reg, native) if client else Reading(tools=[], constraints=[])
        trace["reading"] = reading.model_dump()
        rules = interpret(q, reading, reg.a.scopes, reg.a.brief.record.text)
        trace["rules"] = [r.model_dump() for r in rules]
        row = build(reg, rules, client, trace, previous)
        trace["status"] = "accepted" if row["allocations_json"] else "insufficient"
    except Exception as exc:
        trace.update(status="fallback", error=type(exc).__name__)
        if isinstance(exc, Rejected):
            trace["rejection"] = str(exc)
        row = dict(case_id=q.case_id, allocations_json=[], unallocated_budget_usd=float(q.budget_usd),
                   decision_metrics_json=[], creative_recommendations_json=[], comparisons_json=[],
                   evidence_refs_json=[dict(source_id=q.case_id, detail="Request budget and objective")],
                   rationale="Hold the entire budget. Case processing or validation failed. Review evidence before spending.")
    trace["calls"] = previous["calls"] if previous else client.calls[start:] if client else []
    if previous:
        trace["inference_case_seconds"] = previous.get("inference_case_seconds", previous["elapsed_seconds"])
    trace["elapsed_seconds"] = perf_counter() - began
    return row, trace


def save_checkpoint(path, payload):
    with NamedTemporaryFile(dir=path.parent, delete=False, mode="w",
                            encoding="utf8", newline="\n") as temp:
        pending = Path(temp.name)
        try:
            json.dump(payload, temp, ensure_ascii=False, allow_nan=False)
            temp.write("\n")
            temp.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)


def run(tools, requests, directory, client, *, native=False, inspector=None, checkpoint=None):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    inspector = inspector or Inspector()
    rows = []
    counts = Counter()
    if checkpoint is not None:
        saved = directory / "checkpoint"
        saved.mkdir(exist_ok=True)
        manifest = dict(signature=checkpoint, model=[MODEL, DIGEST] if client else None, native=native)
        config = saved / "manifest.json"
        if config.exists():
            if json.loads(config.read_text(encoding="utf8")) != manifest:
                raise ValueError("checkpoint code, dataset or inference configuration changed")
        else:
            save_checkpoint(config, manifest)
    with (directory / "traces.jsonl").open("w", encoding="utf8", newline="\n") as stream:
        for q in requests.values():
            path = saved / (q.case_id + ".json") if checkpoint is not None else None
            if path and path.exists():
                record = json.loads(path.read_text(encoding="utf8"))
                row, trace = record["row"], record["trace"]
                if row["case_id"] != q.case_id or trace["case_id"] != q.case_id:
                    raise ValueError("checkpoint case identity mismatch")
                counts["resumed"] += 1
            else:
                row, trace = process(tools, q, inspector, client, native)
                # Retry transient case failures on a later invocation.
                if path and trace["status"] != "fallback":
                    save_checkpoint(path, dict(row=row, trace=trace))
            rows.append(row)
            counts[trace["status"]] += 1
            if "rejection" in trace:
                counts["rejected"] += 1
            stream.write(json.dumps(trace, ensure_ascii=False) + "\n")
            stream.flush()
    path = directory / "decisions.csv"
    write_csv(path, rows)
    verify_csv(path, requests)
    if requests is tools.samples:
        counts["sample_allocation_matches"] = sum(compare_samples(rows, tools.worked).values())
    return dict(processed=len(rows), **counts)
