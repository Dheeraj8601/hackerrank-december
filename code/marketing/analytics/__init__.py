"""Historical metrics. The request defines qualification, never the funnel proxy."""
import re
from datetime import date
from decimal import Decimal as D
from math import sqrt


def ratio(n, d, scale=1):
    if n is None or d is None or d <= 0:
        return None
    return D(n) * scale / D(d)


def wilson(n, d):
    if n is None or not d or not 0 <= n <= d:
        return None
    z = 1.95996398454
    p = n / d
    center = p + z*z / (2*d)
    margin = z * sqrt((p*(1-p) + z*z/(4*d))/d)
    return tuple(100 * max(0, min(1, (center + sign*margin)/(1+z*z/d))) for sign in (-1, 1))


def latest(rows):
    if not rows:
        return None
    day = max(x.record.reported_on for x in rows)
    values = [x for x in rows if x.record.reported_on == day]
    if any(x.record != values[0].record for x in values):
        raise ValueError("conflicting snapshots")
    return values[0]


def economics(count, spend, unit, credit=None):
    contribution = None if count is None or unit is None else count * unit
    incentive = None if credit is None or count is None else count * credit
    net = None if contribution is None or spend is None else contribution - spend
    if net is not None and incentive is not None:
        net -= incentive
    return contribution, incentive, net


def terms(request, ads, limits):
    if request.outcome_value_usd is not None:
        return request.outcome_value_usd, None
    if len(ads) != 1:
        return None, None
    ad = next(iter(ads))
    signed = re.search(r"published and effective on (\d{4}-\d\d-\d\d)", request.question)
    if signed and date.fromisoformat(signed[1]) <= request.as_of:
        prices = re.findall(r"\$(-?[\d.]+)(?: per qualifying unit)? for " + re.escape(ad) + r"\b",
                            request.question)
        if len(prices) == 1:
            return D(prices[0]), None
    for limit in limits:
        match = re.search(r"full \$(\d+) booking\. Contribution is \$(-?[\d.]+) per qualifying",
                          limit.record.reason)
        if match and request.incentive_cost_usd is not None and len(limits) == 1:
            return D(match[2]), D(match[1])
    return None, None


class Analysis:
    def __init__(self, tools, case_id):
        self.request = tools.requests[case_id]
        self.brief = tools.get_client_brief(self.request.campaign_id)
        self.scopes = {x.record.scope_id: x for x in tools.get_case_scope(case_id)}
        self.deliveries = {x.record.delivery_id: x for x in tools.get_delivery_performance(case_id)}
        self.ads = {x.record.ad_id: x.record for x in tools.get_creative_details(case_id)}
        self.limits = tools.get_case_ad_limits(case_id)
        self.outcomes = tools.get_outcome_reports(case_id)
        self.secondary = tools.get_secondary_metric_reports(case_id)
        self.comparisons = tools.get_ab_comparisons(case_id)
        self.source = "marketing_requests.csv" if case_id in tools.scored else "sample_marketing_requests.csv"
        self.segments = tools.get_video_segments(case_id)
        self.media_digest = tools.media_digest

    def metrics(self, ids):
        q = self.request
        ids = tuple(dict.fromkeys(ids))
        rows = [self.deliveries[i] for i in ids]
        pairs = {(x.record.scope_id, x.record.ad_id) for x in rows}
        limits = [x for x in self.limits if (x.record.scope_id, x.record.ad_id) in pairs]
        scopes = [self.scopes[s] for s in sorted({s for s, _ in pairs})]
        outcomes, secondary, issues, conflicts = [], [], [], []
        for i in ids:
            for group, candidates in (
                (outcomes, [x for x in self.outcomes if x.record.delivery_id == i
                            and x.record.stage == "outcome" and x.record.event == q.success_event]),
                (secondary, [x for x in self.secondary if x.record.delivery_id == i
                             and x.record.metric == q.secondary_metric]),
            ):
                try:
                    result = latest(candidates)
                    if result:
                        group.append(result)
                except ValueError:
                    issues.append("conflicting snapshots")
                    conflicts.extend(candidates)
        definitions = {x.record.measurement_definition for x in outcomes}
        windows = {x.record.window_days for x in secondary}
        if len(windows) > 1:
            issues.append("mixed secondary windows")
        if len(definitions) > 1:
            issues.append("mixed outcome definitions")
        partial = any(re.search("placeholder|incomplete|partial window|reconciliation pending", s or "", re.I)
                      for s in definitions)
        if partial:
            issues.append("incomplete definition")
        def total(group, field):
            values = [getattr(x.record, field) for x in group]
            if values and len(values) == len(ids) and None not in values:
                return sum(values)
            return None

        spend = total(rows, "spend_usd")
        impressions = total(rows, "impressions")
        clicks = total(rows, "clicks")
        count = total(outcomes, "count") if not partial and len(definitions) == 1 else None
        n = total(secondary, "numerator") if len(windows) == 1 else None
        d = total(secondary, "denominator") if len(windows) == 1 else None
        rate = ratio(n, d, 100)
        meets = None if rate is None else (rate <= q.secondary_limit_pct
                                           if q.secondary_operator == "<=" else rate >= q.secondary_limit_pct)
        unit, reservation = terms(q, {a for _, a in pairs}, limits)
        projected = reservation is not None
        units = count
        if projected:
            units = int(reservation * count // spend) if count is not None and spend else None
        contribution, incentive, net = economics(units, reservation if projected else spend,
                                                 unit, q.incentive_cost_usd)
        evidence = rows + outcomes + secondary + conflicts + limits + scopes + [self.brief]
        refs = [x.reference for x in evidence]
        dates = [x.record.reported_on for x in outcomes + secondary]
        window = dict(deliveries=[x.record.delivery_date for x in rows], as_of=q.as_of,
                      reported=dates, secondary_days=sorted(windows), definitions=sorted(
                          s for s in definitions if s))
        inputs = dict(request=(self.source, q.case_id), campaign_id=q.campaign_id, success_event=q.success_event,
                      secondary=q.secondary_metric, spend=spend, clicks=clicks, impressions=impressions,
                      outcomes=count, numerator=n, denominator=d, unit=unit, units=units,
                      incentive=q.incentive_cost_usd, reservation=reservation)
        metrics = {}

        def add(name, value, formula, reason="no deliveries", forecast=False, pending=False):
            status = ("pending" if pending else "unavailable") if value is None else (
                "projected" if forecast else "confirmed")
            metrics[name] = dict(value=value, formula=formula, inputs=inputs, window=window,
                                 references=refs, status=status, missing=reason if value is None else None)

        for name in ("spend", "impressions", "clicks"):
            add(name, inputs[name], "sum delivery " + name)
        add("ctr_pct", ratio(clicks, impressions, 100), "100 * clicks / impressions", "no impressions")
        add("cpc", ratio(spend, clicks), "spend / clicks", "no clicks")
        pending = any(x.record.count is None and x.record.settles_on for x in outcomes)
        missing = ", ".join(issues) or ("pending outcome" if pending else "missing qualifying report")
        add("max_confirmed_outcomes", count, "sum latest qualifying counts", missing, pending=pending)
        add("conversion_pct", ratio(count, clicks, 100), "100 * qualifying outcomes / clicks",
            missing if count is None else "no clicks", pending=pending)
        add("cost_per_outcome", ratio(spend, count), "spend / qualifying outcomes",
            missing if count is None else "zero qualifying outcomes", pending=pending)
        sec_pending = any(x.record.numerator is None and x.record.settles_on for x in secondary)
        add("secondary_pct", rate, "100 * sum numerator / sum denominator",
            "pending secondary" if sec_pending else "missing counts, invalid denominator or mixed windows",
            pending=sec_pending)
        for label in ("return", "cancellation"):
            if label + "_rate" in q.secondary_metric:
                add(label + "s", n, "sum " + q.secondary_metric + " numerators",
                    "missing or incompatible secondary observations", pending=sec_pending)
        for name, value, formula in [
            ("contribution", contribution, "units * signed unit value"),
            ("incentive_cost", incentive, "units * per-unit incentive"),
            ("net_value", net, "contribution - applicable incentives - media cost"),
        ]:
            add(name, value, formula, missing if count is None else
                "no applicable financial terms or projection basis", projected, pending)
        primary = metrics[q.objective]
        interval = wilson(n, d)
        if not rows:
            state = "unavailable"
        elif "conflicting snapshots" in issues:
            state = "conflicting"
        elif primary["value"] is None or rate is None:
            state = "incomplete"
        elif projected or interval is None or interval[0] <= float(q.secondary_limit_pct) <= interval[1]:
            state = "limited"
        else:
            state = "sufficient"
        if not ids:
            issues.append("no deliveries")
        if primary["missing"]:
            issues.append(primary["missing"])
        if metrics["secondary_pct"]["missing"]:
            issues.append(metrics["secondary_pct"]["missing"])
        if projected:
            issues.append("full reservation projection assumes unchanged yield")
        if interval and interval[0] <= float(q.secondary_limit_pct) <= interval[1]:
            issues.append("secondary interval crosses limit")
        return dict(metrics=metrics, primary=primary, objective=q.objective, secondary=metrics["secondary_pct"],
                    meets_limit=meets, threshold=(q.secondary_operator, q.secondary_limit_pct),
                    quality=state, limitations=issues, secondary_ci95=interval, sample_size=d,
                    freshness_days=(q.as_of-min(dates)).days if dates else None,
                    coverage=(len(outcomes), len(secondary), len(ids)), limits=limits, scopes=scopes,
                    delivery_ids=ids, eligible=bool(scopes) and all(x.record.eligible for x in scopes),
                    temporal_valid=all(day <= q.as_of for day in dates))
