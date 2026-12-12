import csv
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pytest

from marketing.loaders import read_csv, readonly
from marketing.media import inspect_asset
from marketing.tools import Tools, visible

ROOT = Path(__file__).resolve().parents[1] / "dataset"


@pytest.fixture(scope="module")
def data():
    return Tools(ROOT)


def test_release_csv(data):
    assert (len(data.scored), len(data.samples), len(data.worked)) == (500, 37, 37)
    assert data.samples.keys() == data.worked.keys()
    assert len(data.briefs) == 30
    assert sum(x.outcome_value_usd is None for x in data.scored.values()) == 464
    assert sum(x.incentive_cost_usd is None for x in data.scored.values()) == 490
    with (ROOT / "marketing_requests.csv").open(encoding="utf8", newline="") as file:
        for row in csv.DictReader(file):
            request = data.scored[row["case_id"]]
            assert request.interpretation_input()["question"] == row["question"]


@pytest.mark.parametrize("name,count", [
    ("ads", 221), ("case_scopes", 1239), ("ad_limits", 792), ("delivery_report", 2155),
    ("outcome_reports", 4571), ("secondary_reports", 2193), ("ab_tests", 210),
    ("video_segment_metrics", 594),
])
def test_schema_integrity_and_keys(data, name, count):
    with readonly(ROOT / (name + ".sqlite")) as db:
        assert db.execute("pragma integrity_check").fetchone()[0] == "ok"
        assert not list(db.execute(f"pragma foreign_key_list({name})"))
        assert any(r["pk"] for r in db.execute(f"pragma table_info({name})"))
        assert len(data.tables[name]) == db.execute(f"select count(*) from {name}").fetchone()[0] == count
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            db.execute("create table forbidden(n)")


def test_catalog_and_associations(data):
    assert not data.unreferenced
    assert len(data.media) == 88
    assert sum(a.mime == "image/jpeg" for a in data.media.values()) == 60
    assert sum(a.mime == "video/mp4" for a in data.media.values()) == 28
    for asset in data.media.values():
        assert not asset.error
        if asset.mime == "image/jpeg":
            assert asset.width > 0 and asset.height > 0
    for campaign in data.briefs:
        overview = data.get_campaign_overview(campaign)
        assert overview["brief"].record.campaign_id == campaign
        assert overview["catalog"]
        for item in overview["catalog"]:
            assert item.record.campaign_id == campaign
            assert set(item.record.media_path.splitlines()) <= data.media.keys()


def test_all_cases(data):
    deliveries = set()
    for case, request in data.requests.items():
        markets = data.get_market_performance(case)
        assert markets
        assert {s.record.scope_id for s in data.get_available_markets(case)} == {
            key for key, group in markets.items() if group["market"].record.eligible == 1}
        ads = {v.record.ad_variant_id for v in data.get_creative_variants(case)}
        for asset in data.get_creative_media(case):
            ad = data.tables["ads"][asset.reference.ad_id]
            assert ad.ad_id in ads and asset.record.path in ad.media_path.splitlines()
        for item in data.get_case_ad_limits(case):
            assert max(item.record.reported_on, item.record.effective_on) <= request.as_of
            assert item.record.ad_id in ads and item.record.scope_id in markets
        for scope, group in markets.items():
            for item in group["deliveries"]:
                d = item.record
                assert d.scope_id == scope and d.ad_id in ads
                assert d.delivery_date <= request.as_of
                assert data.tables["ads"][d.ad_id].campaign_id == request.campaign_id
                if case in data.scored:
                    deliveries.add(d.delivery_id)
        for tool in (data.get_outcome_reports, data.get_secondary_metric_reports,
                     data.get_ab_comparisons, data.get_video_segments):
            for item in tool(case):
                ref = item.reference
                assert ref.case_id == case and ref.campaign_id == request.campaign_id
                assert ref.delivery_date <= ref.reported_on <= request.as_of
                assert ref.scope_id in markets and ref.ad_id in ads
                assert data.tables[ref.source_table][ref.source_id] == item.record
    assert len(deliveries) == 1584


@pytest.mark.parametrize("table,method", [
    ("outcome_reports", "get_outcome_reports"),
    ("secondary_reports", "get_secondary_metric_reports"),
    ("ab_tests", "get_ab_comparisons"),
    ("video_segment_metrics", "get_video_segments"),
])
def test_complete_published_set(data, table, method):
    expected = set()
    late = 0
    for key, row in data.tables[table].items():
        d = data.tables["delivery_report"][row.delivery_id]
        case = data.tables["case_scopes"][d.scope_id].case_id
        if case in data.scored:
            if row.reported_on <= data.scored[case].as_of:
                expected.add((case, key))
            else:
                late += 1
    assert expected
    assert {(case, item.reference.source_id) for case in data.scored
            for item in getattr(data, method)(case)} == expected
    if table.endswith("reports"):
        assert late > 0


def test_pending_and_deadline(data):
    case = "case_01"
    request = data.samples[case]
    rows = data.get_secondary_metric_reports(case)
    pending = next(r.record for r in rows if r.record.report_id == "secondary-report_04")
    assert pending.numerator is None and pending.settles_on > request.decision_deadline
    assert pending not in [r.record for r in data.get_secondary_metric_reports(
        case, request.as_of - timedelta(days=1))]
    with pytest.raises(ValueError, match="cutoff"):
        data.get_outcome_reports(case, request.decision_deadline)


def test_time_boundaries():
    day = date(2026, 1, 1)
    cutoff = day + timedelta(days=2)
    deadline = cutoff + timedelta(days=3)
    assert visible(day, day, cutoff)
    assert visible(day, cutoff, cutoff)
    assert not visible(day, cutoff + timedelta(days=1), cutoff)
    assert not visible(day, deadline + timedelta(days=1), cutoff)
    assert not visible(day, None, cutoff)
    assert not visible(None, day, cutoff)
    with pytest.raises(ValueError, match="conflicting"):
        visible(cutoff, day, cutoff)
    with pytest.raises(ValueError, match="conflicting"):
        visible(day, cutoff, cutoff, day)


def test_bad_identifier(data):
    with pytest.raises(ValueError, match="unknown"):
        data.get_case_scope("case_999999")
    with pytest.raises(ValueError, match="unknown"):
        data.get_client_brief("not-an-id")


def test_duplicate_csv(tmp_path):
    with (ROOT / "marketing_requests.csv").open(encoding="utf8", newline="") as stream:
        header, first = next(reader := csv.reader(stream)), next(reader)
    path = tmp_path / "duplicate.csv"
    with path.open("w", encoding="utf8", newline="") as stream:
        csv.writer(stream).writerows([header, first, first])
    with pytest.raises(ValueError, match="duplicate"):
        read_csv(path)


def test_missing_database(tmp_path):
    path = tmp_path / "absent.sqlite"
    with pytest.raises(FileNotFoundError), readonly(path):
        pass
    assert not path.exists()


@pytest.mark.parametrize("name", ["missing.jpg", "broken.jpg", "broken.mp4", "../escape.jpg"])
def test_bad_media(tmp_path, name):
    folder = tmp_path / "media"
    folder.mkdir()
    if name.startswith("broken"):
        (folder / name).write_bytes(b"broken")
    assert inspect_asset(tmp_path, "media/" + name).error


def test_peer_context(data):
    seen = set()
    for case, request in data.requests.items():
        for peer in data.get_peer_evidence(case):
            assert peer["market"].record.case_id is None
            assert peer["ad"].record.ad_source == "peer"
            assert peer["ad"].record.campaign_id == request.campaign_id
            assert peer["delivery"].record.delivery_date <= request.as_of
            seen.add(peer["delivery"].record.delivery_id)
            for row in peer["outcome_reports"] + peer["secondary_reports"]:
                assert row.record.reported_on <= request.as_of
    assert seen
