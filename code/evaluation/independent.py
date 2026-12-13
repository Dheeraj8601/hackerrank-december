"""Audit emitted CSV using only the standard library and the release records."""
import argparse
import csv
import json
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from decimal import Decimal as D
from itertools import combinations
from pathlib import Path


HEADER = ("case_id", "allocations_json", "unallocated_budget_usd", "decision_metrics_json",
          "creative_recommendations_json", "comparisons_json", "evidence_refs_json", "rationale")
OBJECT_KEYS = {
    "allocations_json": {"ad_variant_id", "scope", "allocation_usd"},
    "decision_metrics_json": {"ad_variant_id", "scope", "primary", "secondary"},
    "creative_recommendations_json": {"ad_variant_id", "element", "proposed_change", "reference"},
    "comparisons_json": {"status", "comparison_id", "arms", "varied", "held_fixed"},
    "evidence_refs_json": {"source_id", "detail"},
}
METRIC = {"name", "value", "unit", "status"}
STATUSES = {"confirmed", "pending", "unavailable", "partial_window", "projected"}
TABLES = ("case_scopes", "ads", "delivery_report", "ad_limits", "outcome_reports",
          "secondary_reports", "ab_tests", "video_segment_metrics")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def table(root, name):
    with closing(sqlite3.connect((root / f"{name}.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        columns = db.execute(f"PRAGMA table_info({name})").fetchall()
        keys = [row["name"] for row in sorted(columns, key=lambda row: row["pk"]) if row["pk"]]
        return {"/".join(row[key] for key in keys): dict(row)
                for row in db.execute(f"SELECT * FROM {name}")}


def money(value):
    require(type(value) in {D, int, str}, "non-numeric money")
    number = D(value)
    require(number.is_finite() and 0 <= number == number.quantize(D(".01")), "invalid cents")
    return number


def pair(item):
    return item["scope"]["scope_id"], item["ad_variant_id"]


def read_output(output, requests):
    txt = output.read_bytes().decode("utf8", errors="strict")
    require("\r" not in txt and txt.endswith("\n"), "LF line endings")
    reader = csv.reader(txt.splitlines(keepends=True), strict=True)
    require(tuple(next(reader)) == HEADER, "incorrect header")
    seen = set()
    for raw in reader:
        require(len(raw) == len(HEADER), "incorrect column count")
        row = dict(zip(HEADER, raw))
        case = row["case_id"]
        require(case in requests and case not in seen, f"{case}: missing request or duplicate case")
        require(bool(row["rationale"].strip()), f"{case}: empty rationale")
        seen.add(case)
        for key, fields in OBJECT_KEYS.items():
            def invalid_constant(value):
                raise ValueError(f"{case}: invalid JSON constant {value}")
            value = json.loads(row[key], parse_float=D, parse_constant=invalid_constant)
            require(isinstance(value, list) and all(isinstance(obj, dict) and fields <= obj.keys()
                    for obj in value), f"{case}: {key} schema")
            row[key] = value
        yield row
    require(seen == requests.keys(), "incomplete record coverage")


def close(actual, expected):
    return actual is not None and abs(D(actual) - expected) <= max(D("0.000000001"), abs(expected)*D("1e-13"))


def latest_reports(reports, cutoff, predicate):
    result = {}
    for row in reports:
        if row["reported_on"] > cutoff or not predicate(row):
            continue
        delivery = row["delivery_id"]
        if delivery not in result or row["reported_on"] > result[delivery]["reported_on"]:
            result[delivery] = row
        elif row["reported_on"] == result[delivery]["reported_on"]:
            require(row == result[delivery], f"{delivery}: conflicting reports")
    return result


def check_metrics(metric, request, deliveries, tables, *, funded, bundle):
    case = request["case_id"]
    for name in ("primary", "secondary"):
        field = metric[name]
        require(METRIC <= field.keys() and field["status"] in STATUSES, f"{case}: metric schema")
        if field["status"] in {"pending", "unavailable"}:
            require(field["value"] is None, f"{case}: unsettled metric value")
    primary, secondary = metric["primary"], metric["secondary"]
    objective = request["objective"]
    operator = request["secondary_operator"]
    threshold = D(request["secondary_limit_pct"])
    require(primary["name"] == objective and secondary["name"] == request["secondary_metric"]
            and {"operator", "limit", "meets_limit"} <= secondary.keys()
            and secondary["operator"] == operator and secondary["limit"] == threshold,
            f"{case}: objective or secondary schema")
    ids = {d["delivery_id"] for d in deliveries}
    cutoff = request["as_of"]
    outcomes = latest_reports(tables["outcome_reports"].values(), cutoff,
        lambda row: row["delivery_id"] in ids and row["event"] == request["success_event"]
        and row["stage"] == "outcome")
    secondary_reports = latest_reports(tables["secondary_reports"].values(), cutoff,
        lambda row: row["delivery_id"] in ids and row["metric"] == request["secondary_metric"])
    spend = sum(D(str(row["spend_usd"])) for row in deliveries)
    require(metric["spend_usd"] == spend, f"{case}: historical spend")
    counts = [row["count"] for row in outcomes.values()]
    definitions = {row["measurement_definition"] for row in outcomes.values()}
    incomplete = any(re.search(r"placeholder|incomplete|partial window|reconciliation pending",
                               definition or "", re.I) for definition in definitions)
    count = None
    if outcomes.keys() == ids and len(definitions) == 1 and not incomplete and None not in counts:
        count = sum(counts)
    require(metric["qualifying_outcomes"] == count, f"{case}: qualifying counts")
    nums = [row["numerator"] for row in secondary_reports.values()]
    dens = [row["denominator"] for row in secondary_reports.values()]
    rate = None
    if (secondary_reports.keys() == ids and len({row["window_days"] for row in secondary_reports.values()}) == 1
            and None not in nums + dens and sum(dens) > 0):
        rate = D(sum(nums)) * 100 / sum(dens)
    passes = None if rate is None else rate <= threshold if operator == "<=" else rate >= threshold
    require((secondary["value"] is None if rate is None else close(secondary["value"], rate))
            and secondary["meets_limit"] is passes, f"{case}: secondary recomputation")
    if objective == "cost_per_outcome":
        require(close(primary["value"], spend / count) if count else primary["value"] is None,
                f"{case}: cost per outcome")
    if objective == "max_confirmed_outcomes":
        require(primary["value"] == count, f"{case}: qualifying volume")
    if objective == "net_value" and request["outcome_value_usd"] and count is not None:
        value = D(request["outcome_value_usd"]) - D(request["incentive_cost_usd"] or 0)
        require(close(primary["value"], value * count - spend), f"{case}: contribution")
    if funded and not bundle:
        require(count and spend and passes and primary["value"] is not None and primary["value"] > 0,
                f"{case}: funded without eligible performance")
        require(all(not row["settles_on"] or row["settles_on"] <= cutoff
                    for row in (*outcomes.values(), *secondary_reports.values())), f"{case}: funded unsettled")
    return count, spend


def check_budget(plan, request, scopes, chosen_limits):
    case, question, cutoff = (request[key] for key in ("case_id", "question", "as_of"))
    total = sum(plan.values())
    spending = defaultdict(D)
    for (scope, ad), price in plan.items():
        spending[scope] += price
        limit = chosen_limits.get((scope, ad))
        if limit:
            if limit["max_spend_usd"] is not None:
                require(price <= money(str(limit["max_spend_usd"])), f"{case}: ad cap")
            if "Signed indivisible booking" in limit["reason"]:
                require(len(plan) == 1 and price == money(str(limit["max_spend_usd"])), f"{case}: indivisible")
    for scope, spend in spending.items():
        cap = scopes[scope]["max_spend_usd"]
        require(cap is None or spend <= money(str(cap)), f"{case}: scope cap")
    if not plan:
        return
    budget = money(request["budget_usd"])
    if re.search(r"at most one|one more \$", question, re.I):
        require(len(plan) == 1, f"{case}: mutually exclusive placements")
    if re.search(r"full-budget alternatives|must spend the full budget|allocate the entire budget|one more \$",
                 question, re.I):
        require(total == budget, f"{case}: full booking")
    for pattern, comparison in (
        (r"(?:minimum spend of|spend at least) \$([\d.]+)", lambda value: total >= value),
        (r"(?:maximum spend of|spend at most) \$([\d.]+)", lambda value: total <= value),
        (r"(?:reserve|hold back) \$([\d.]+)", lambda value: total <= budget - value),
    ):
        for match in re.finditer(pattern, question, re.I):
            require(comparison(D(match[1].rstrip("."))), f"{case}: request spending constraint")
    shared = re.search(r"shared cap covers (ad_\d+) and (ad_\d+) together", question, re.I)
    if shared:
        cap = max((day, D(amount)) for day, amount in re.findall(
            r"shared cap published and effective on ([\d-]+) (?:was|is) \$(\d+)", question, re.I) if day <= cutoff)[1]
        require(sum(price for (_, ad), price in plan.items() if ad in shared.groups()) <= cap, f"{case}: shared cap")


def check_signed_bundle(plan, metrics, request, scopes):
    question, case = request["question"], request["case_id"]
    places = {row["region"]: key for key, row in scopes.items() if row["case_id"] == case}
    standalone = {
        (places[region], ad): (D(price), int(count), int(installs), int(losses))
        for price, ad, region, count, installs, losses in re.findall(
            r"spend \$(\d+) on (ad_\d+) in (.+?) for (\d+) qualifying orders from (\d+) installs with (\d+)",
            question)
    }
    block = re.search(
        r"Two-market bundle: spend \$(\d+) on (.*?) (ad_\d+) for (\d+) qualifying orders and "
        r"\$(\d+) on (.*?) (ad_\d+) for (\d+)\. The bundle projects (\d+) uninstall from (\d+) "
        r".+? installs and (\d+) from (\d+)", question)
    require(len(standalone) == 2 and block is not None, f"{case}: fixed offer transcription")
    bundle = {(places[block[i+1]], block[i+2]): (D(block[i]), int(block[i+3]), int(block[j+1]), int(block[j]))
              for i, j in ((1, 9), (5, 11))}
    combinations_of_offers = [dict(items) for n in (1, 2) for items in combinations(standalone.items(), n)]
    matches = [option for option in [*combinations_of_offers, bundle]
               if plan == {placement: totals[0] for placement, totals in option.items()}]
    require(len(matches) == 1, f"{case}: fixed bookings overlap or changed price")
    option = matches[0]
    regional = re.search(r"(\d+)% uninstall cap in every funded market", question)
    for key, (_, count, installs, losses) in option.items():
        metric = metrics[key]
        require((metric.get("projected_outcomes"), metric.get("projected_installs"), metric.get("projected_losses"))
                == (count, installs, losses), f"{case}: signed forecast counts")
        if regional:
            require(losses * 100 <= installs * int(regional[1]), f"{case}: regional secondary limit")
    require(sum(losses for _, _, _, losses in option.values()) * 100
            <= sum(installs for _, _, installs, _ in option.values()) * D(request["secondary_limit_pct"]),
            f"{case}: combined secondary limit")


def audit(root, output, *, samples=False):
    root = root.resolve()
    with (root / ("sample_marketing_requests.csv" if samples else "marketing_requests.csv")).open(
            encoding="utf-8-sig", newline="") as stream:
        requests = {row["case_id"]: row for row in csv.DictReader(stream)}
    require(len(requests) == (37 if samples else 500), "release case count")
    tables = {name: table(root, name) for name in TABLES}
    scopes, ads, deliveries = (tables[name] for name in TABLES[:3])
    source = {key: (name, record) for name, rows in tables.items() for key, record in rows.items()}
    briefs = {match.group() for path in (root / "campaign_briefs").glob("*.md")
              for match in re.finditer(r"`campaign_\d+`", path.read_text(encoding="utf8"))}
    totals = Counter()
    scenarios = Counter()
    for row in read_output(output, requests):
        case = row["case_id"]
        q = requests[case]
        plans = row["allocations_json"]
        plan = {pair(item): money(item["allocation_usd"]) for item in plans}
        require(len(plan) == len(plans) and all(price > 0 for price in plan.values()), f"{case}: duplicate or zero allocation")
        remaining = money(row["unallocated_budget_usd"])
        require(sum(plan.values()) + remaining == money(q["budget_usd"]), f"{case}: budget mismatch")
        metrics = {pair(item): item for item in row["decision_metrics_json"]}
        require(len(metrics) == len(row["decision_metrics_json"]) and plan.keys() <= metrics.keys(),
                f"{case}: allocation metric coverage")
        keys = set()
        for reference in row["evidence_refs_json"]:
            key = reference["source_id"]
            require(key not in keys and isinstance(reference["detail"], str) and reference["detail"].strip(),
                    f"{case}: citation schema")
            keys.add(key)
            if key in {case, q["campaign_id"]}:
                require(key == case or f"`{key}`" in briefs, f"{case}: campaign brief unresolved")
                continue
            name, record = source[key]
            delivery = deliveries[record["delivery_id"]] if "delivery_id" in record else {}
            sid = record.get("scope_id") or delivery.get("scope_id")
            if sid:
                require(scopes[sid]["case_id"] in {case, None}, f"{case}: citation from another case")
            ad = record.get("ad_id") or delivery.get("ad_id")
            if ad:
                require(ads[ad]["campaign_id"] == q["campaign_id"], f"{case}: citation from another campaign")
            for day in (record.get("reported_on"), record.get("effective_on"), delivery.get("delivery_date")):
                require(day is None or day <= q["as_of"], f"{case}: future citation")
            totals["citations"] += 1
        require({case, q["campaign_id"]} <= keys, f"{case}: missing request or brief citation")
        chosen_limits = {}
        bundle = "fixed booking options" in q["question"].lower()
        for (scope, ad), metric in metrics.items():
            group = [record for record in deliveries.values() if record["scope_id"] == scope
                     and record["ad_id"] == ad and record["delivery_date"] <= q["as_of"]]
            require(group and all(record["delivery_id"] in keys for record in group), f"{case}: unbacked metrics")
            funded = (scope, ad) in plan
            count, spend = check_metrics(metric, q, group, tables, funded=funded, bundle=bundle)
            if not funded:
                continue
            require(scopes[scope]["case_id"] == case and scopes[scope]["eligible"] == 1
                    and ads[ad]["ad_source"] == "campaign" and ads[ad]["campaign_id"] == q["campaign_id"],
                    f"{case}: ineligible placement")
            limits = [limit for limit in tables["ad_limits"].values()
                      if (limit["scope_id"], limit["ad_id"]) == (scope, ad)
                      and max(limit["effective_on"], limit["reported_on"]) <= q["as_of"]]
            if limits:
                dates = max((limit["effective_on"], limit["reported_on"]) for limit in limits)
                current = [limit for limit in limits if (limit["effective_on"], limit["reported_on"]) == dates]
                require(len(current) == 1 and current[0]["limit_id"] in keys, f"{case}: applicable limit")
                limit = chosen_limits[scope, ad] = current[0]
                capacity = limit["remaining_capacity"]
                require(capacity is None or count and plan[scope, ad] * count <= spend * capacity, f"{case}: capacity")
                signed = re.search(r"full \$(\d+) booking\. Contribution is \$(-?[\d.]+) per qualifying",
                                   limit["reason"])
                if q["objective"] == "net_value" and not q["outcome_value_usd"] and signed:
                    reservation, unit = D(signed[1]), D(signed[2])
                    expected = (reservation * count // spend) * (unit - D(q["incentive_cost_usd"] or 0)) - reservation
                    require(plan[scope, ad] == reservation and metric["primary"]["status"] == "projected"
                            and close(metric["primary"]["value"], expected) and expected > 0,
                            f"{case}: signed reservation contribution")
            if "projected_outcomes" in metric and not bundle:
                require(metric["projected_outcomes"] == plan[scope, ad] * count // spend, f"{case}: forecast basis")
            totals["funded_placements"] += 1
        check_budget(plan, q, scopes, chosen_limits)
        if bundle and plan:
            check_signed_bundle(plan, metrics, q, scopes)
        for comparison in row["comparisons_json"]:
            for field in ("arms", "varied", "held_fixed"):
                require(isinstance(comparison[field], list) and all(isinstance(x, str) for x in comparison[field]),
                        f"{case}: comparison schema")
            if comparison["status"] == "analyzed":
                require(comparison.get("finding") and all(any(
                    key.startswith(f"{comparison['comparison_id']}/{arm}/") for key in keys)
                    for arm in comparison["arms"]), f"{case}: completed comparison evidence")
            else:
                require(comparison["status"] == "proposed" and comparison["comparison_id"] is None
                        and comparison.get("decision_rule"), f"{case}: proposed comparison schema")
                if "estimated_cost_usd" in comparison:
                    cost = money(comparison["estimated_cost_usd"])
                    require(money(comparison["available_for_test_usd"]) == remaining
                            and comparison["fits_budget"] is (cost <= remaining), f"{case}: test budget")
        totals.update(records=1, funded_cases=int(bool(plan)), held_cases=int(not plan),
                      allocated=sum(plan.values()), unallocated=remaining)
        scenarios[q["objective"]] += 1
    return dict(totals), dict(scenarios)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--samples", action="store_true")
    args = parser.parse_args()
    print(audit(args.dataset, args.output, samples=args.samples))
