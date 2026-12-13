"""Recheck accepted allocations against source evidence, independently of candidate ranking."""
import csv
import json
from collections import defaultdict
from decimal import Decimal as D, InvalidOperation

from ..agent.constraints import number, value
from ..creative.clearance import copy_clearance
from ..creative.verified import creative_proof
from ..models import WorkedPlan
from ..optimization import signed_options

HEADER = tuple(WorkedPlan.model_fields)


class Rejected(ValueError):
    pass


def check(ok, code):
    if not ok:
        raise Rejected(code)


def amount(v):
    check(type(v) in (float, int, D), "numeric")
    n = D(str(v))
    try:
        check(n.is_finite() and n >= 0 and n == n.quantize(D(".01")), "numeric")
    except InvalidOperation as exc:
        raise Rejected("numeric") from exc
    return n


def key(row):
    return row["scope"]["scope_id"], row["ad_variant_id"]


def validate(row, reg, rules):
    a = reg.a
    q = a.request
    check(tuple(row) == HEADER and row["case_id"] == q.case_id and row["rationale"].strip(), "schema")
    WorkedPlan.model_validate(row)
    json.dumps(row, allow_nan=False)
    ids = {x["source_id"] for x in row["evidence_refs_json"] if x.get("detail")}
    check(ids == set(reg.refs) and len(ids) == len(row["evidence_refs_json"]), "evidence")
    metrics = {key(m): m for m in row["decision_metrics_json"]}
    check(len(metrics) == len(row["decision_metrics_json"]), "duplicate metrics")
    for k, metric in metrics.items():
        check(k[0] in a.scopes and k[1] in reg.ads and metric["primary"]["name"] == q.objective
              and metric["secondary"]["name"] == q.secondary_metric, "objective")
    for item in row["creative_recommendations_json"]:
        ad = item["ad_variant_id"]
        check(ad in reg.ads and ad in ids, "creative evidence")
        check(all(isinstance(item.get(field), str) and item[field].strip()
                  for field in ("element", "reference", "proposed_change")), "creative schema")
        if item["element"] == "copy":
            check(item["reference"] in (reg.ads[ad].ad_copy or ""), "creative evidence")
    for item in row["comparisons_json"]:
        check(item.get("status") in {"analyzed", "proposed"}, "comparison status")
        for field in ("arms", "varied", "held_fixed"):
            check(isinstance(item.get(field), list) and
                  all(isinstance(x, str) and x.strip() for x in item[field]), "comparison fields")
        check(len(item["arms"]) >= 2 or item["status"] == "analyzed", "comparison arms")
        if item["status"] == "analyzed":
            members = [r for r in a.comparisons if r.record.comparison_id == item["comparison_id"]]
            check(members and set(item["arms"]) == {r.record.arm_id for r in members}
                  and all(r.reference.source_id in ids for r in members)
                  and isinstance(item.get("finding"), str) and item["finding"].strip(), "comparison")
        else:
            check(item["comparison_id"] is None and isinstance(item.get("decision_rule"), str)
                  and item["decision_rule"].strip(), "test design")
            if "estimated_cost_usd" in item:
                charge = amount(item["estimated_cost_usd"])
                left = amount(item["available_for_test_usd"])
                check(left == amount(row["unallocated_budget_usd"]) and
                      item.get("fits_budget") is (charge <= left), "test budget")
    spend = defaultdict(D)
    plan = {}
    for item in row["allocations_json"]:
        s, ad = key(item)
        check((s, ad) not in plan, "duplicate")
        price = amount(item["allocation_usd"])
        check(price > 0 and (s, ad) in metrics, "allocation")
        plan[s, ad] = price
        spend[s] += price
        scope = a.scopes[s].record
        check(all(s in r.value.split(",") for r in rules if r.kind == "scope_filter"), "scope restriction")
        check(scope.case_id == q.case_id and scope.eligible == 1 and reg.ads[ad].ad_source == "campaign"
              and reg.ads[ad].campaign_id == q.campaign_id, "eligibility")
        check(scope.max_spend_usd is None or spend[s] <= scope.max_spend_usd, "scope cap")
        check(all(ad != r.value for r in rules if r.kind == "exclude") and
              all(ad == r.value for r in rules if r.kind == "require"), "ad restriction")
        if value(rules, "creative_copy"):
            check(copy_clearance(value(rules, "creative_copy"), reg.ads[ad]), "creative clearance")
        deliveries = [i for i, d in a.deliveries.items() if (d.record.scope_id, d.record.ad_id) == (s, ad)]
        check(deliveries and set(deliveries) <= ids, "evidence")
        result = a.metrics(deliveries)
        if value(rules, "misroutes"):
            for delivery in deliveries:
                audits = [r.record for r in a.secondary if r.record.delivery_id == delivery
                          and r.record.metric == "live_mode_misrouting_rate"]
                check(audits, "routing")
                audit = max(audits, key=lambda r: r.reported_on)
                check(audit.numerator == 0 and audit.denominator, "routing")
        data = result["primary"]["inputs"]
        limits = [x.record for x in a.limits if x.record.scope_id == s and x.record.ad_id == ad]
        handoff = None
        if limits:
            limits.sort(key=lambda x: (x.effective_on, x.reported_on), reverse=True)
            limit = limits[0]
            check(limit.max_spend_usd is None or price <= limit.max_spend_usd, "ad cap")
            if "Signed trafficking handoff" in limit.reason:
                handoff = limit
            if "Signed indivisible booking" in limit.reason:
                check(price == limit.max_spend_usd and len(row["allocations_json"]) == 1, "fixed")
            if limit.remaining_capacity is not None:
                check(data["outcomes"] and price * data["outcomes"] <= limit.remaining_capacity * data["spend"],
                      "capacity")
        asset = value(rules, "creative_asset")
        if handoff or asset:
            proof = creative_proof(a, asset, handoff, ad, deliveries)
            check(proof and any(item["ad_variant_id"] == ad and item["element"] == "approved video cue"
                                and proof in item["reference"] for item in row["creative_recommendations_json"]),
                  "creative clearance")
            if handoff:
                check(all(x.record.segment_report_id in ids for x in a.segments
                          if x.record.delivery_id in deliveries), "served window citation")
        if value(rules, "bundle"):
            continue
        check(data["outcomes"] and data["spend"] and data["outcomes"] >= number(rules, "min_count"),
              "outcomes")
        secondary = metrics[s, ad]["secondary"]
        check(result["meets_limit"] is True and secondary["meets_limit"] is True
              and secondary["value"] == float(result["secondary"]["value"])
              and secondary["operator"] == q.secondary_operator and secondary["limit"] == float(q.secondary_limit_pct),
              "secondary")
        primary = result["primary"]["value"]
        check(metrics[s, ad]["primary"]["status"] == result["primary"]["status"] and
              metrics[s, ad]["qualifying_outcomes"] == data["outcomes"] and
              metrics[s, ad]["spend_usd"] == float(data["spend"]), "metric evidence")
        check(primary is not None and primary > 0 and metrics[s, ad]["primary"]["value"] == float(primary),
              "objective")
        if q.objective == "net_value":
            check(data["unit"] is not None and (data["reservation"] is None or
                  data["reservation"] == price), "finance")
        if value(rules, "max_cpo"):
            check(data["spend"] / data["outcomes"] <= number(rules, "max_cpo"), "cost")
    total = sum(spend.values(), D(0))
    check(total + amount(row["unallocated_budget_usd"]) == q.budget_usd, "budget")
    if not plan:
        return
    check(not any(r.mandatory and r.confidence == "unresolved" for r in rules), "unresolved")
    check(total <= q.budget_usd - number(rules, "reserve") and
          number(rules, "min_spend") <= total <= number(rules, "max_spend", q.budget_usd), "budget")
    if value(rules, "single"):
        check(len(plan) == 1, "single")
    if value(rules, "shared_ads"):
        shared = value(rules, "shared_ads").split(",")
        check(sum(v for (_, ad),v in plan.items() if ad in shared) <= number(rules, "shared_cap"), "shared cap")
    if value(rules, "full") or "one more $" in q.question.lower():
        check(total == q.budget_usd, "full")
    if value(rules, "bundle"):
        offers = [o for o in signed_options(q, a.scopes, rules) if {k: p for k,p,*_ in o} == plan]
        check(len(offers) == 1, "bundle")
        offer = offers[0]
        check(sum(x[3] for x in offer)*100 <= q.secondary_limit_pct*sum(x[4] for x in offer)
              and all(n*100 <= d*number(rules, "market_pct", 100) for _,_,_,n,d in offer), "secondary")


def write_csv(path, rows):
    with path.open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=HEADER, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
                             if k.endswith("_json") else v for k, v in row.items()})


def read_csv(path, requests):
    check(b"\r" not in path.read_bytes(), "LF")
    with path.open(encoding="utf8", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        check(tuple(reader.fieldnames or ()) == HEADER, "schema")
        found = {}
        for item in reader:
            for k in HEADER:
                if k.endswith("_json"):
                    item[k] = json.loads(item[k], parse_constant=lambda _: check(False, "numeric"))
                    check(isinstance(item[k], list) and all(isinstance(x, dict) for x in item[k]), "schema")
            record = WorkedPlan.model_validate(item)
            check(record.case_id in requests and record.case_id not in found and
                  record.rationale.strip() and record.evidence_refs_json, "case")
            found[record.case_id] = record.model_dump()
            found[record.case_id]["unallocated_budget_usd"] = record.unallocated_budget_usd
            check(len({key(x) for x in record.allocations_json}) == len(record.allocations_json), "duplicate")
            check(sum((amount(x["allocation_usd"]) for x in record.allocations_json), D(0)) +
                  amount(record.unallocated_budget_usd) == requests[record.case_id].budget_usd, "budget")
        check(list(found) == list(requests), "coverage")
        return found


def verify_csv(path, requests):
    read_csv(path, requests)


def compare_samples(rows, worked):
    """Report allocation agreement only, without feeding examples into the planner."""
    def amounts(items):
        return {key(x): amount(x["allocation_usd"]) for x in items}
    check({row["case_id"] for row in rows} == set(worked) and len(rows) == len(worked), "coverage")
    return {row["case_id"]: amounts(row["allocations_json"]) == amounts(worked[row["case_id"]].allocations_json)
            for row in rows}
