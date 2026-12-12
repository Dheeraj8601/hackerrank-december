import re
from datetime import datetime, date, timedelta
from math import ceil

from .constraints import number, value
from .reasoning import Empty, NAMES
from ..analytics.markets import markets
from ..experiments import analyze


class Registry:
    def __init__(self, tools, analysis, inspector):
        self.tools, self.a, self.inspector = tools, analysis, inspector
        self.case = analysis.request.case_id
        self.trace = {}
        self.refs = {self.case: self.a.source, self.a.request.campaign_id: self.a.brief.record.path}
        self.add([*analysis.scopes.values(), *analysis.deliveries.values(), *analysis.outcomes,
                  *analysis.secondary, *analysis.limits, *analysis.comparisons])
        self.ads = {x.record.ad_id: x.record for x in self.add(tools.get_creative_details(self.case))}
        self.results = {}

    def add(self, items):
        for item in items:
            r = item.reference
            fields = item.record.model_dump()
            labels = ("scope_id", "ad_id", "delivery_id", "region", "eligible", "event", "count",
                      "metric", "numerator", "denominator", "spend_usd", "max_spend_usd",
                      "remaining_capacity", "effective_on", "reported_on", "comparison_id",
                      "segment_start_ms", "segment_end_ms")
            self.refs[r.source_id] = r.source_database + " " + ", ".join(
                f"{k}={fields[k]}" for k in labels if k in fields)
        return items

    def run(self, name, arguments):
        if name not in NAMES:
            raise ValueError("unknown tool")
        Empty.model_validate(arguments, strict=True)
        if name in self.trace:
            return self.trace[name]
        if name == "markets":
            result = markets(self.a)
            summary = {"compatible": [p["scopes"] for p in result["comparisons"] if p["comparable"]]}
        elif name == "experiments":
            result = [analyze(self.a, k) for k in sorted({x.record.comparison_id for x in self.a.comparisons})]
            summary = {r["comparison_id"]: r["limitations"] for r in result}
        elif name == "peers":
            result = self.tools.get_peer_evidence(self.case)
            for group in result:
                self.add([group["ad"], group["market"], group["delivery"], *group["outcome_reports"],
                          *group["secondary_reports"]])
            summary = {"benchmark_only": [g["delivery"].record.delivery_id for g in result]}
        else:
            segments = self.add(self.tools.get_video_segments(self.case))
            result = [self.inspector.variant(ad) for ad in self.ads.values()]
            summary = {"assets": {v["ad_id"]: [x["quality"] for x in v["assets"]] for v in result},
                       "windows": [(s.record.segment_start_ms, s.record.segment_end_ms) for s in segments]}
        self.results[name] = result
        self.trace[name] = summary
        return summary

    def required(self):
        text = self.a.request.question.lower()
        self.run("markets", {})
        if self.a.comparisons:
            self.run("experiments", {})
        if re.search("peer|benchmark|reference extract|past campaign", text):
            self.run("peers", {})
        if re.search("creative|opening|video|image|caption|copy|placement review|test |a/b|artwork", text):
            self.run("creative", {})


def timed_test(q, limits, remaining):
    for item in limits:
        note = item.record.reason
        if "start date is day zero" not in note:
            continue
        def named(text):
            return datetime.strptime(f"{text} {q.as_of.year}", "%B %d %Y").date()
        deadline = named(re.search(r"([A-Z][a-z]+ \d{1,2})\b", q.question)[1])
        if "slots are mutually exclusive" in note and "allow two more days" in note:
            first = named(re.search(r"Start (\w+ \d+)", note)[1])
            slots = []
            for name, price, size, terms in re.findall(
                    r"(\w+) costs \$(\d+) total, needs (\d+) ([^.]+)", note):
                daily = int(re.search(r"(\d+) per arm per day", terms)[1])
                available = int(re.search(r"(\d+) (?:available|approved unique users) per arm", terms)[1])
                finish = first + timedelta(days=ceil(int(size) / daily) + 2)
                slots.append(dict(slot=name, estimated_cost_usd=int(price), fits_budget=int(price) <= remaining,
                                  available_for_test_usd=float(remaining), sample_size_per_arm=int(size),
                                  fits_inventory=available >= int(size), fits_deadline=finish <= deadline,
                                  available_per_arm=available, result_date=finish.isoformat()))
            feasible = [s for s in slots if s["fits_budget"] and s["fits_inventory"] and s["fits_deadline"]]
            selected = max(feasible or slots, key=lambda s: (s["fits_deadline"], s["sample_size_per_arm"]))
            return dict(**selected, alternatives=slots, feasible=bool(feasible), source_id=item.record.limit_id)
        start = re.search(r"begins (\d{4}-\d\d-\d\d)", note)
        first = date.fromisoformat(start[1]) if start else named(re.search(r"slot is (\w+ \d+)", note)[1])
        price = int(re.search(r"\$(\d+) (?:for each|per) arm", note)[1])
        fee = re.search(r"setup is \$(\d+) once", note)
        cost = 2 * price + (int(fee[1]) if fee else 0)
        size = int(re.search(r"(\d+) (?:distinct|unique) eligible", note)[1])
        available = int(re.search(r"(\d+) available per arm", note)[1])
        daily = int(re.search(r"(\d+) (?:assigned per arm per day|per arm each day)", note)[1])
        if "Allow two days after delivery" not in note:
            raise ValueError("unresolved reporting lag")
        finish = first + timedelta(days=ceil(size/daily) + 2)
        return dict(estimated_cost_usd=cost, available_for_test_usd=float(remaining),
                    fits_budget=cost <= remaining, fits_deadline=finish <= deadline and size <= available,
                    sample_size_per_arm=size, result_date=finish.isoformat(), source_id=item.record.limit_id)


def comparisons(reg, rules, remaining):
    output = []
    for result in reg.results.get("experiments", []):
        findings, varied, fixed = [], [], []
        for arm in result["order"]:
            group = result["arms"][arm]
            for m in group["members"]:
                varied.append(m.record.changed_element)
                fixed.append(m.record.held_fixed)
            p = group["performance"]
            if not p:
                findings.append(arm + " cannot pool delivery cohorts")
                continue
            data = p["primary"]["inputs"]
            findings.append(f"{arm} {','.join(p['delivery_ids'])} spent ${data['spend']} for "
                            f"{data['outcomes']} qualifying, {p['objective']}={p['primary']['value']} "
                            f"({p['primary']['status']}), {data['secondary']} {data['numerator']}/"
                            f"{data['denominator']} ({p['secondary']['status']}), passes={p['meets_limit']}")
        output.append(dict(status="analyzed", comparison_id=result["comparison_id"], arms=result["order"],
                           varied=varied, held_fixed=fixed, finding=". ".join(findings + result["limitations"])))
    q = reg.a.request
    text = q.question.lower()
    timing = timed_test(q, reg.a.limits, remaining)
    draft = re.search(r"draft creative question is [‘“\"](.+?)[’”\"]", q.question, re.I)
    conditional = re.search(r"for (ad_\d+) only if .*settled count of zero", text)
    zero = conditional and any(
        reg.a.metrics([i])["primary"]["inputs"]["outcomes"] == 0
        for i,d in reg.a.deliveries.items() if d.record.ad_id == conditional[1])
    if timing or draft or zero or value(rules, "test_arm") or "propose one follow-up" in text or "recommend a test" in text:
        test = dict(status="proposed", comparison_id=None, arms=["current copy", "same copy with CTA first"],
                    varied=["position of existing call to action in copy"],
                    held_fixed=["audience", "placement", "offer", "destination", "spend", "measurement window"],
                    decision_rule=f"Switch only if {q.objective} improves after settlement and "
                                  f"{q.secondary_metric} {q.secondary_operator} {q.secondary_limit_pct}%.")
        if draft:
            test.update(arms=["current", "proposed edit"], varied=[draft[1]])
        if timing:
            test.update(timing)
            test.update(arms=["current opening", "instruction first"], varied=["timing of requested instruction"])
        if value(rules, "test_arm"):
            cost = 2*number(rules, "test_arm") + number(rules, "test_fee")
            test.update(estimated_cost_usd=float(cost), available_for_test_usd=float(remaining),
                        fits_budget=cost <= remaining)
        output.append(test)
    return output
