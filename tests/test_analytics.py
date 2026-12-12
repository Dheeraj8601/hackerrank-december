from decimal import Decimal as D

import pytest

from marketing.analytics import Analysis, economics, ratio, wilson
from marketing.analytics.markets import markets, differences
from marketing.experiments import analyze
from marketing.tools import Tools


@pytest.fixture(scope="module")
def tools():
    return Tools()


@pytest.fixture
def sample(tools):
    return Analysis(tools, "case_01")


def change(evidence, **updates):
    return evidence.model_copy(update={"record": evidence.record.model_copy(update=updates)})


def test_historical_metrics(sample):
    result = sample.metrics(["delivery_01", "delivery_01"])
    m = result["metrics"]
    assert m["spend"]["value"] == 72
    assert m["ctr_pct"]["value"] == D("2.625")
    assert m["cpc"]["value"] == D(72)/168
    assert m["conversion_pct"]["value"] == D(1200)/168
    assert m["max_confirmed_outcomes"]["value"] == 12
    assert result["primary"]["value"] == 6
    assert result["secondary"]["value"] == 12 and result["meets_limit"] is False
    assert m["net_value"]["value"] is None
    for metric in m.values():
        assert metric["references"] and metric["formula"] and metric["window"]


@pytest.mark.parametrize("n,d", [(0, 0), (1, None), (None, 10)])
def test_missing_rate(n, d):
    assert ratio(n, d) is None and wilson(n, d) is None


def test_finance(tools):
    assert economics(3, D("5"), D("-2"), D("0.50")) == (D("-6"), D("1.50"), D("-12.50"))
    assert economics(3, D("5"), None)[2] is None
    report = Analysis(tools, "case_36")
    values = {report.metrics([i])["primary"]["inputs"]["unit"] for i in report.deliveries}
    assert values == {D("22"), D("25")}
    projection = Analysis(tools, "case_343").metrics(["delivery_1075"])
    assert projection["primary"]["status"] == "projected"
    assert projection["primary"]["value"] == D("57.30")


def test_worked_value(tools):
    sample = Analysis(tools, "case_12")
    for item in tools.worked["case_12"].decision_metrics_json:
        ids = [i for i, r in sample.deliveries.items() if r.record.ad_id == item["ad_variant_id"]
               and r.record.scope_id == item["scope"]["scope_id"]]
        assert sample.metrics(ids)["primary"]["value"] == D(str(item["primary"]["value"]))


@pytest.mark.parametrize("word", ["returns", "cancellations"])
def test_loss_counts(tools, word):
    q = next(q for q in tools.scored.values() if word[:-1] + "_rate" in q.secondary_metric)
    a = Analysis(tools, q.case_id)
    x = next(x.record for x in a.secondary if x.record.metric == q.secondary_metric
             and x.record.numerator is not None)
    result = a.metrics([x.delivery_id])
    assert result["metrics"][word]["value"] == x.numerator


def test_pending_conflicts_and_duplicates(sample):
    assert sample.metrics(["delivery_04"])["secondary"]["status"] == "pending"
    x = next(x for x in sample.outcomes if x.record.report_id == "outcome-report_02")
    sample.outcomes.append(x)
    assert sample.metrics(["delivery_01"])["primary"]["value"] == 6
    sample.outcomes.append(change(x, count=100))
    assert sample.metrics(["delivery_01"])["quality"] == "conflicting"


def test_experiment(sample):
    exp = analyze(sample, "ab-test_01")
    assert exp["order"] == ["arm_01", "arm_02"]
    assert exp["arms"]["arm_01"]["performance"]["delivery_ids"] == ("delivery_01",)
    assert exp["difference"] == 3 and exp["relative_pct"] == 50
    assert exp["secondary_difference_pp"] == -8
    assert exp["primary_ci95"] is None
    with pytest.raises(ValueError):
        analyze(sample, "unrelated")


def test_optional_count_model(sample):
    assert analyze(sample, "ab-test_01")["yield_ratio_ci95"] is None
    low, high = analyze(sample, "ab-test_01", independent_poisson=True)["yield_ratio_ci95"]
    assert low < 1 < high


def test_overlap_and_partial_experiment(sample):
    first, second = sample.comparisons
    sample.comparisons = [first]
    assert not analyze(sample, "ab-test_01")["supports_funding"]
    sample.comparisons.append(second.model_copy(update={"reference": first.reference}))
    result = analyze(sample, "ab-test_01")
    assert "shared variant" in result["limitations"] and not result["supports_funding"]


def test_forecast_and_zero_outcomes(sample):
    sample.outcomes = [change(x, count=0) if x.record.stage == "outcome" else x
                       for x in sample.outcomes]
    result = sample.metrics(["delivery_01"])
    assert result["primary"]["value"] is None
    assert result["metrics"]["max_confirmed_outcomes"]["value"] == 0
    assert result["metrics"]["conversion_pct"]["value"] == 0


def test_small_and_unequal(sample):
    low, high = wilson(1, 2)
    assert low == pytest.approx(9.453, abs=.01) and high == pytest.approx(90.547, abs=.01)
    sample.secondary = [change(x, denominator=4) if x.record.delivery_id == "delivery_01" else x
                        for x in sample.secondary]
    assert "unequal secondary denominators" in analyze(sample, "ab-test_01")["limitations"]
    sample.outcomes = []
    assert analyze(sample, "ab-test_01")["difference"] is None


def test_mixed_windows(sample):
    sample.secondary = [change(x, window_days=90) if x.record.delivery_id == "delivery_01" else x
                        for x in sample.secondary]
    assert sample.metrics(["delivery_01", "delivery_02"])["secondary"]["value"] is None
    assert not analyze(sample, "ab-test_01")["supports_funding"]
    assert markets(sample)["comparisons"][0]["difference"] is None


def test_markets(sample):
    sample.scopes["scope_29"] = change(sample.scopes["scope_29"], eligible=0, country="CA",
                                       channel="other")
    result = markets(sample)
    assert not result["comparisons"][0]["comparable"]
    assert {x["scope"].record.country for x in result["markets"].values()} == {"CA", "US"}
    assert len({x["scope"].record.channel for x in result["markets"].values()}) == 2
    sample.deliveries = {}
    assert all(x["performance"]["quality"] == "unavailable" for x in markets(sample)["markets"].values())
    assert differences(-1, 2) == (3, None)


def test_full_archive(tools):
    objectives = set()
    for case in tools.requests:
        a = Analysis(tools, case)
        objectives.add(a.request.objective)
        for item in markets(a)["markets"].values():
            assert item["performance"]["temporal_valid"]
        for key in {x.record.comparison_id for x in a.comparisons}:
            result = analyze(a, key)
            for arm in result["arms"].values():
                assert all(m.record.comparison_id == key for m in arm["members"])
    assert objectives == {"cost_per_outcome", "net_value", "max_confirmed_outcomes"}
