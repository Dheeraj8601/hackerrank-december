from itertools import combinations

from . import ratio


def differences(a, b):
    """Second minus first. Relative change requires a positive baseline."""
    if a is None or b is None:
        return None, None
    return b - a, ratio(b - a, a, 100)


def compatible(a, b):
    x, y = a["primary"], b["primary"]
    return (a["objective"] == b["objective"] and x["status"] == y["status"]
            and all(x["inputs"][k] == y["inputs"][k] for k in ("request", "success_event", "secondary"))
            and all(x["window"][k] == y["window"][k] for k in ("secondary_days", "definitions"))
            and a["quality"] in ("limited", "sufficient")
            and b["quality"] in ("limited", "sufficient"))


def markets(analysis):
    groups = {}
    for key, scope in analysis.scopes.items():
        ids = [i for i, d in analysis.deliveries.items() if d.record.scope_id == key]
        groups[key] = dict(scope=scope, performance=analysis.metrics(ids))
    pairs = []
    for left, right in combinations(groups, 2):
        a, b = [groups[k]["performance"] for k in (left, right)]
        valid = compatible(a, b) and a["eligible"] and b["eligible"]
        objective = a["objective"]
        def measure(row):
            x = row["primary"]
            if objective == "cost_per_outcome":
                return x["value"]
            basis = x["inputs"]["reservation"] or x["inputs"]["spend"]
            return ratio(x["value"], basis)
        delta = differences(measure(a), measure(b)) if valid else (None, None)
        pairs.append(dict(scopes=(left, right), comparable=valid and delta[0] is not None,
                          basis=objective if objective == "cost_per_outcome" else objective + "/USD",
                          difference=delta[0], relative_pct=delta[1],
                          interpretation="Descriptive only. Check scope caps and secondary compliance."))
    return dict(markets=groups, comparisons=pairs)
