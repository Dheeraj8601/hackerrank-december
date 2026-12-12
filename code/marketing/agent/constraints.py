import re
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Hint(Strict):
    kind: Literal["spend", "geography", "channel", "audience", "ad", "creative",
                  "minimum", "reservation", "pricing", "test", "other"]
    quote: str = Field(min_length=1, max_length=220)
    mandatory: bool


class Reading(Strict):
    tools: list[Literal["markets", "experiments", "creative", "peers"]] = Field(max_length=4)
    constraints: list[Hint] = Field(max_length=4)


class Explanation(Strict):
    focus: Literal["efficiency", "value", "volume", "evidence"]
    caveat: Literal["historical", "projected", "unresolved"]
    evidence: Literal["limit", "secondary", "outcome", "uncertainty"] = "outcome"


class Rule(Strict):
    kind: str
    source: str
    quote: str
    value: str | None
    units: str
    mandatory: bool = True
    confidence: Literal["verified", "unresolved"] = "verified"


PATTERNS = {
    "min_count": (r"at least (\d+) confirmed outcomes", "outcomes"),
    "min_spend": (r"(?:minimum spend of|spend at least) \$(\d+(?:\.\d+)?)", "USD"),
    "max_spend": (r"(?:maximum spend of|spend at most) \$(\d+(?:\.\d+)?)", "USD"),
    "reserve": (r"(?:reserve|hold back) \$(\d+(?:\.\d+)?)", "USD"),
    "max_cpo": (r"cost per outcome (?:at most|no more than) \$(\d+(?:\.\d+)?)", "USD"),
    "exclude": (r"(?:exclude|do not fund) (ad_\d+)", "ad_id"),
    "require": (r"(?:must fund|fund only|only fund) (ad_\d+)", "ad_id"),
    "market_pct": (r"(\d+)% uninstall cap in every funded market", "percent"),
    "test_arm": (r"at least \$(\d+) of media per arm", "USD"),
    "test_fee": (r"one-time \$(\d+) setup fee", "USD"),
}


def interpret(q, reading, scopes=None, brief=""):
    rules = []
    def add(kind, quote, value, units, mandatory=True):
        rules.append(Rule(kind=kind, source=q.case_id, quote=quote, value=value, units=units,
                          mandatory=mandatory, confidence="verified" if value is not None else "unresolved"))
    for field, unit in (("budget_usd", "USD"), ("secondary_limit_pct", "percent"),
                        ("secondary_operator", "operator"), ("objective", "objective"),
                        ("success_event", "event"), ("outcome_value_usd", "USD"),
                        ("incentive_cost_usd", "USD")):
        value = getattr(q, field)
        if value is not None:
            add(field, str(value), str(value), unit)
    for kind, (pattern, unit) in PATTERNS.items():
        for match in re.finditer(pattern, q.question, re.I):
            add(kind, match[0], match[1], unit, not kind.startswith("test_"))
    for kind, phrase in (("single", "at most one"), ("single", "one more $"),
                         ("bundle", "fixed booking options"), ("full", "full-budget alternatives"),
                         ("full", "must spend the full budget"), ("full", "allocate the entire budget")):
        if phrase in q.question.lower():
            start = q.question.lower().index(phrase)
            add(kind, q.question[start:start+len(phrase)], "1", "flag")
    shared = re.search(r"shared cap covers (ad_\d+) and (ad_\d+) together", q.question, re.I)
    if shared:
        add("shared_ads", shared[0], ",".join(shared.groups()), "ad_ids")
        versions = [m for m in re.finditer(
            r"shared cap published and effective on ([\d-]+) (?:was|is) \$(\d+)", q.question, re.I)
                    if date.fromisoformat(m[1]) <= q.as_of]
        if versions:
            latest = max(versions, key=lambda m: m[1])
            add("shared_cap", latest[0], latest[2], "USD")
        else:
            add("shared_cap", shared[0], None, "USD")
    if "live-mode" in q.question.lower() and "zero" in q.question.lower():
        add("misroutes", q.question, "0", "events")
    for match in re.finditer(r"placement approval requires[^.]*|signed storefront artwork clearance[^.]*",
                             q.question, re.I):
        add("creative", match[0], None, "approval")
    for hint in reading.constraints:
        if hint.quote not in q.question:
            raise ValueError("unanchored language constraint")
        if any(r.quote == hint.quote for r in rules):
            continue
        # A lone adjective copied from qualification prose cannot identify an ad.
        if hint.kind == "ad" and re.fullmatch(r"[A-Za-z]+(?:-[A-Za-z]+)*", hint.quote):
            vocabulary = set(re.findall("[a-z]+", (brief + " " + q.success_event).lower()))
            words = set(hint.quote.lower().split("-"))
            if words <= vocabulary and not words & {"exclude", "only", "must", "never", "without"}:
                add("qualification_context", hint.quote, q.success_event, "event", False)
                continue
        if hint.kind in ("geography", "channel", "audience") and scopes:
            fields = {"geography": ("region", "country"), "channel": ("channel", "platform"),
                      "audience": ("audience",)}[hint.kind]
            matches = [s for s, market in scopes.items() if any(
                getattr(market.record, attr) == hint.quote for attr in fields)]
            if matches and hint.mandatory:
                add("scope_filter", hint.quote, ",".join(sorted(matches)), hint.kind)
                continue
        # An interpretation may abstain but cannot introduce a price, cap or new eligibility.
        add(hint.kind, hint.quote, None, "text", hint.mandatory)
    return rules


def value(rules, kind, default=None):
    found = {x.value for x in rules if x.kind == kind and x.confidence == "verified"}
    if len(found) > 1:
        raise ValueError("conflicting constraint " + kind)
    return next(iter(found), default)


def number(rules, kind, default=0):
    return Decimal(value(rules, kind, str(default)))
