"""Linear rollout optimization with explicit indivisible alternatives."""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_DOWN
from itertools import combinations
import re

from ..agent.constraints import number, value
from ..analytics import latest

CENT = D(".01")


@dataclass(frozen=True)
class Candidate:
    key: tuple
    cap: D
    score: D
    fixed: D | None
    metrics: dict
    reasons: tuple


def candidates(analysis, rules):
    q = analysis.request
    grouped = defaultdict(list)
    for i, entry in analysis.deliveries.items():
        grouped[entry.record.scope_id, entry.record.ad_id].append(i)
    result = {}
    for key, ids in sorted(grouped.items()):
        scope, ad = key
        market = analysis.scopes[scope].record
        report = analysis.metrics(ids)
        inputs = report["primary"]["inputs"]
        count, spend = inputs["outcomes"], inputs["spend"]
        cap = q.budget_usd if market.max_spend_usd is None else market.max_spend_usd
        limits = [x.record for x in report["limits"]]
        reasons = []
        fixed = None
        if limits:
            recent = max((r.effective_on, r.reported_on) for r in limits)
            active = [r for r in limits if (r.effective_on, r.reported_on) == recent]
            for r in active:
                if r.max_spend_usd is not None:
                    cap = min(cap, r.max_spend_usd)
                if r.remaining_capacity is not None:
                    if count and spend:
                        cap = min(cap, spend * r.remaining_capacity / count)
                    else:
                        reasons.append("capacity cannot be valued")
                if "Signed indivisible booking" in r.reason:
                    fixed = r.max_spend_usd
                if "Signed trafficking handoff" in r.reason:
                    reasons.append("served creative approval needs verification")
            if len(active) > 1:
                reasons.append("conflicting limits")
        if inputs["reservation"] is not None:
            fixed = inputs["reservation"]
        if value(rules, "full"):
            if fixed is not None and fixed != q.budget_usd:
                reasons.append("inconsistent full booking")
            fixed = q.budget_usd
        if value(rules, "single") and "one more $" in q.question.lower():
            fixed = q.budget_usd
        if not market.eligible:
            reasons.append("ineligible scope")
        if any(scope not in r.value.split(",") for r in rules if r.kind == "scope_filter"):
            reasons.append("scope restriction")
        if value(rules, "misroutes"):
            for i in ids:
                audit = latest([x for x in analysis.secondary if x.record.delivery_id == i
                                and x.record.metric == "live_mode_misrouting_rate"])
                if not audit or audit.record.numerator != 0 or not audit.record.denominator:
                    reasons.append("missing or failed routing audit")
        if value(rules, "exclude") == ad or value(rules, "require", ad) != ad:
            reasons.append("ad restriction")
        if cap <= 0 or (fixed is not None and (fixed <= 0 or fixed > cap)):
            reasons.append("insufficient clearance")
        if not value(rules, "bundle"):
            if report["meets_limit"] is not True:
                reasons.append("secondary failed or unknown")
            if not count or not spend or report["quality"] in ("incomplete", "conflicting", "unavailable"):
                reasons.append("missing positive settled evidence")
            if count is None or count < number(rules, "min_count"):
                reasons.append("insufficient confirmed outcomes")
            if value(rules, "max_cpo") and count and spend / count > number(rules, "max_cpo"):
                reasons.append("cost ceiling")
        score = D(count)/spend if count and spend else D(0)
        if q.objective == "net_value":
            net = report["primary"]["value"]
            if net is None or net <= 0:
                reasons.append("missing or nonpositive contribution")
            else:
                score = net / (inputs["reservation"] or spend)
        if any(r.mandatory and r.confidence == "unresolved" for r in rules):
            reasons.append("unresolved mandatory restriction")
        result[key] = Candidate(key, cap.quantize(CENT, rounding=ROUND_DOWN), score,
                                fixed, report, tuple(reasons))
    return result


def signed_options(q, scopes, rules):
    """Parse explicit standalone and overlapping two-market offers from signed prose."""
    if not value(rules, "bundle"):
        return []
    regions = {x.record.region: k for k, x in scopes.items()}
    singles = []
    for price, ad, region, count, installs, losses in re.findall(
            r"spend \$(\d+) on (ad_\d+) in (.+?) for (\d+) qualifying orders from (\d+) installs with (\d+) expected", q.question):
        singles.append(((regions[region], ad), D(price), int(count), int(losses), int(installs)))
    bundle = re.search(r"bundle: spend \$(\d+) on (.+?) (ad_\d+) for (\d+) qualifying orders and "
                       r"\$(\d+) on (.+?) (ad_\d+) for (\d+).*?projects (\d+) uninstall from (\d+) "
                       r".+? installs and (\d+) from (\d+)", q.question)
    if len(singles) != 2 or not bundle:
        raise ValueError("unresolved fixed plan")
    offers = [list(items) for n in (1, 2) for items in combinations(singles, n)]
    offers.append([((regions[bundle[j+1]], bundle[j+2]), D(bundle[j]), int(bundle[j+3]),
                    int(bundle[k]), int(bundle[k+1])) for j, k in ((1, 9), (5, 11))])
    return offers


def passes_offer(q, offer, rules):
    losses, installs = sum(x[3] for x in offer), sum(x[4] for x in offer)
    if not installs or q.secondary_operator != "<=" or 100 * losses > q.secondary_limit_pct * installs:
        return False
    return all(d > 0 and 100*n <= number(rules, "market_pct", 100)*d for _, _, _, n, d in offer)


def optimize(q, scopes, options, rules):
    budget = min(q.budget_usd - number(rules, "reserve"), number(rules, "max_spend", q.budget_usd))
    available = [x for x in options.values() if not x.reasons]
    plans = []
    def consider(plan, score):
        cost = sum(plan.values(), D(0))
        if cost <= budget and cost >= number(rules, "min_spend") and score > 0:
            plans.append((score, -cost, plan))
    if value(rules, "bundle"):
        for offer in signed_options(q, scopes, rules):
            if passes_offer(q, offer, rules) and all(
                    k in options and not options[k].reasons and p <= options[k].cap for k, p, *_ in offer):
                consider({k: p for k, p, *_ in offer}, sum(x[2] for x in offer))
    elif value(rules, "single") or any(x.fixed is not None for x in options.values()):
        for x in available:
            if x.fixed is None and any(c.fixed is not None for c in options.values()):
                continue
            price = x.fixed if x.fixed is not None else min(x.cap, budget)
            score = price * x.score
            if q.objective == "max_confirmed_outcomes":
                data = x.metrics["primary"]["inputs"]
                score = price * data["outcomes"] // data["spend"]
            consider({x.key: price}, score)
    else:
        remaining = budget
        shared = value(rules, "shared_ads", "").split(",")
        shared_room = number(rules, "shared_cap", budget)
        room = {s: x.record.max_spend_usd for s, x in scopes.items()}
        plan = {}
        for x in sorted(available, key=lambda x: (-x.score, x.key)):
            s = x.key[0]
            amount = min(remaining, x.cap, room[s] if room[s] is not None else budget)
            if x.key[1] in shared:
                amount = min(amount, shared_room)
                shared_room -= amount
            if amount > 0:
                plan[x.key] = amount
                remaining -= amount
                if room[s] is not None:
                    room[s] -= amount
        consider(plan, sum(options[k].score*v for k, v in plan.items()))
    return max(plans, key=lambda p: p[:2])[2] if plans else {}
