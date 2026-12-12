"""Arm membership is evidence, not proof of independent assignment."""
from collections import defaultdict
from itertools import combinations

from ..analytics import wilson
from ..analytics.markets import compatible, differences


def rate_ratio_interval(first, second, exposure_a, exposure_b):
    """Conditional score interval for independent Poisson counts per fixed exposure."""
    if (first is None or second is None or min(first, second) < 0 or not first + second
            or not exposure_a or not exposure_b or min(exposure_a, exposure_b) <= 0):
        return None
    low, high = wilson(second, first + second)
    scale = float(exposure_a / exposure_b)
    return (0 if second == 0 else scale * low / (100 - low),
            None if first == 0 else scale * high / (100 - high))


def role(row):
    assignment = row.assignment_method.lower()
    if "control group" in assignment or assignment.startswith("main control"):
        return "control"
    if assignment.startswith(("arm b received", "first treatment", "second treatment")):
        return "treatment"
    return "unknown"


def analyze(analysis, comparison_id, *, independent_poisson=False):
    groups = defaultdict(list)
    for item in analysis.comparisons:
        if item.record.comparison_id == comparison_id:
            groups[item.record.arm_id].append(item)
    if not groups:
        raise ValueError(f"unknown or unpublished comparison {comparison_id}")
    arms = {}
    issues = []
    for key, members in groups.items():
        ids = [m.record.delivery_id for m in members]
        assignments = [m.record.assignment_method.lower() for m in members]
        roles = {role(m.record) for m in members}
        verified = all("disjoint subjects" in s or "roster passed deduplication" in s
                       for s in assignments)
        pool = len(ids) == 1 or verified
        if not pool:
            issues.append("unverified pooling or overlap")
        if not verified and not all("random" in s for s in assignments):
            issues.append("assignment needs review")
        arms[key] = dict(role=next(iter(roles)) if len(roles) == 1 else "unknown",
                         members=members, ads=sorted({m.reference.ad_id for m in members}),
                         deliveries=[analysis.metrics([i]) for i in ids],
                         performance=analysis.metrics(ids) if pool else None)
    keys = sorted(arms, key=lambda k: (arms[k]["role"] != "control", k))
    if len(keys) != 2:
        issues.append("incomplete or multi-arm experiment")
    if any(set(arms[a]["ads"]) & set(arms[b]["ads"]) for a, b in combinations(keys, 2)):
        issues.append("shared variant")
    delta = relative = secondary_delta = None
    candidates = []
    yield_ci = None
    if len(keys) == 2:
        a, b = [arms[k]["performance"] for k in keys]
        if [arms[k]["role"] for k in keys] != ["control", "treatment"]:
            issues.append("control direction unverified")
        if not a or not b or not compatible(a, b):
            issues.append("incomplete or incompatible measurements")
        else:
            if independent_poisson:
                inputs = [p["primary"]["inputs"] for p in (a, b)]
                yield_ci = rate_ratio_interval(inputs[0]["outcomes"], inputs[1]["outcomes"],
                                               inputs[0]["spend"], inputs[1]["spend"])
            if a["sample_size"] != b["sample_size"]:
                issues.append("unequal secondary denominators")
            if a["objective"] != "cost_per_outcome" and (
                    a["primary"]["inputs"]["spend"] != b["primary"]["inputs"]["spend"]):
                issues.append("unequal spend for absolute objective")
            else:
                delta, relative = differences(a["primary"]["value"], b["primary"]["value"])
            secondary_delta = b["secondary"]["value"] - a["secondary"]["value"]
            if any(x["quality"] != "sufficient" for x in (a, b)):
                issues.append("uncertain secondary compliance or projection")
            if any(len(arms[k]["ads"]) != 1 for k in keys):
                issues.append("multiple variants in arm")
            if any(not x["eligible"] for x in (a, b)):
                issues.append("ineligible scope")
            contexts = {(s.record.country, s.record.region, s.record.audience,
                         s.record.channel, s.record.platform, s.record.device,
                         s.record.os, s.record.language, s.record.age_band)
                        for perf in (a, b) for s in perf["scopes"]}
            if len(contexts) > 1:
                issues.append("different placement or audience")
            cautions = {"unequal secondary denominators", "uncertain secondary compliance or projection"}
            if delta is not None and not set(issues) - cautions:
                candidates = [key for key in keys if arms[key]["performance"]["meets_limit"]]
    return dict(comparison_id=comparison_id, arms=arms, order=keys,
                difference=delta, relative_pct=relative, secondary_difference_pp=secondary_delta,
                limitations=sorted(set(issues)), supports_funding=bool(candidates),
                observed_compliant_arms=[k for k in keys if arms[k]["performance"]
                                         and arms[k]["performance"]["meets_limit"]],
                yield_ratio_ci95=yield_ci, primary_ci95=None,
                interpretation="Observed contrasts only. Wilson intervals describe secondary rates. "
                               "Independent primary exposure and variance are unverified.")
