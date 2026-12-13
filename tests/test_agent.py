import csv
import json
from copy import deepcopy
from decimal import Decimal as D
from unittest.mock import Mock

import pytest

from marketing.agent.constraints import Explanation, Hint, Reading, interpret, number
from marketing.agent.ollama_client import Ollama, ModelError, DIGEST, MODEL
from marketing.agent.orchestrator import process, run
from marketing.agent.reasoning import select
from marketing.agent.tool_registry import Registry
from marketing.analytics import Analysis
from marketing.evaluation import HEADER, Rejected, validate, verify_csv
from marketing.models import MarketingRequest
from marketing.optimization import Candidate, candidates, optimize
from marketing.tools import Tools


@pytest.fixture
def request_row():
    return MarketingRequest(case_id="case_01", campaign_id="campaign_01", question="Reserve $20.",
                            as_of="2026-04-01", decision_deadline="2026-04-03", budget_usd=100,
                            objective="cost_per_outcome", success_event="fulfilled", outcome_value_usd=None,
                            incentive_cost_usd=None, secondary_metric="return_rate", secondary_operator="<=",
                            secondary_limit_pct=10)


EMPTY = Reading(tools=[], constraints=[])


def client(monkeypatch, **changes):
    answer = dict(model=MODEL, done=True, message={"content": EMPTY.model_dump_json()})
    answer.update(changes)
    mock = Mock(side_effect=[{"models": [{"name": MODEL, "digest": DIGEST}]}, answer])
    monkeypatch.setattr(Ollama, "request", mock)
    return Ollama()


def test_local_client(monkeypatch):
    local = client(monkeypatch)
    assert local.chat([], schema=Reading) == EMPTY
    assert local.request.call_args.args[1]["options"]["num_ctx"] == 4096


@pytest.mark.parametrize("change", [dict(done=False), dict(done_reason="length"), dict(model="unexpected"),
                                     dict(message={"content": "{"}), dict(message={})])
def test_bad_response(monkeypatch, change):
    with pytest.raises(ModelError):
        client(monkeypatch, **change).chat([], schema=Reading)


def test_wrong_digest(monkeypatch):
    monkeypatch.setattr(Ollama, "request", lambda *_: {"models": [{"name": MODEL, "digest": "wrong"}]})
    with pytest.raises(ModelError):
        Ollama()


def test_timeout_bounded(monkeypatch):
    mock = Mock()
    mock.return_value.request.side_effect = TimeoutError()
    monkeypatch.setattr("marketing.agent.ollama_client.HTTPConnection", mock)
    with pytest.raises(ModelError):
        Ollama()
    assert mock.call_count == 2


def test_tool_boundaries(request_row):
    with pytest.raises(ValueError):
        Registry.run(None, "shell", {})
    with pytest.raises(ValueError):
        Registry.run(None, "markets", {"case_id": "case_02"})
    model = Mock()
    model.chat.return_value = {"tool_calls": [{"function": {"name": "markets", "arguments": {}}}]}
    with pytest.raises(ValueError, match="iteration"):
        select(model, request_row, Mock(), True)
    assert model.chat.call_count == 2


def test_language_constraints(request_row):
    q = request_row.model_copy(update={"question": "Reserve $20. Require at least 9 confirmed outcomes. London only."})
    hint = Hint(kind="geography", quote="London only", mandatory=True)
    rules = interpret(q, Reading(tools=[], constraints=[hint]))
    assert number(rules, "reserve") == 20 and number(rules, "min_count") == 9
    assert rules[-1].confidence == "unresolved"
    with pytest.raises(ValueError):
        interpret(request_row, Reading(tools=[], constraints=[hint]))


def test_partial_and_shared_capacity(request_row):
    scopes = {"s": Mock(record=Mock(max_spend_usd=D(90)))}
    options = {("s", i): Candidate(("s", i), D(60), D(i), None, {}, ()) for i in ("1", "2")}
    assert optimize(request_row, scopes, options, interpret(request_row, EMPTY)) == {
        ("s", "2"): D(60), ("s", "1"): D(20)}
    assert optimize(request_row, scopes, {}, []) == {}


@pytest.fixture(scope="module")
def tools():
    return Tools()


@pytest.fixture
def inspector_stub():
    inspector = Mock()
    inspector.variant.side_effect = lambda ad: {"ad_id": ad.ad_id, "assets": []}
    return inspector


@pytest.mark.parametrize("case", ["case_01", "case_36", "case_54", "case_293", "case_442", "case_343"])
def test_objectives(tools, inspector_stub, case):
    q = tools.requests[case]
    row, trace = process(tools, q, inspector_stub, None)
    assert trace["status"] == "accepted"
    assert all(x["primary"]["name"] == q.objective for x in row["decision_metrics_json"])
    assert sum(D(str(x["allocation_usd"])) for x in row["allocations_json"]) + D(
        str(row["unallocated_budget_usd"])) == q.budget_usd
    if case == "case_54":
        assert len(row["allocations_json"]) == 1
        projections = [m.get("projected_outcomes") for m in row["decision_metrics_json"]]
        assert any(projections)


def test_shared_revision(tools, inspector_stub):
    q = tools.requests["case_82"]
    rules = interpret(q, EMPTY)
    assert number(rules, "shared_cap") == 110
    row, _ = process(tools, q, inspector_stub, None)
    assert sum(x["allocation_usd"] for x in row["allocations_json"]) <= 110


def test_missing_finance_and_zero(tools):
    a = Analysis(tools, "case_01")
    a.request = a.request.model_copy(update={"objective": "net_value"})
    assert all(c.reasons for c in candidates(a, []).values())
    a.request = tools.requests["case_01"]
    a.outcomes = [x.model_copy(update={"record": x.record.model_copy(update={"count": 0})})
                  for x in a.outcomes]
    assert all(c.reasons for c in candidates(a, []).values())


@pytest.mark.parametrize("error", ["duplicate", "ad cap", "eligibility", "secondary", "budget", "evidence"])
def test_validator(tools, inspector_stub, error):
    q = tools.requests["case_01"]
    reg = Registry(tools, Analysis(tools, q.case_id), inspector_stub)
    reg.required()
    row, _ = process(tools, q, inspector_stub, None)
    funds = row["allocations_json"]
    if error == "duplicate":
        funds.append(deepcopy(funds[0]))
    elif error == "ad cap":
        next(x for x in funds if x["allocation_usd"] == 55)["allocation_usd"] += 1
        row["unallocated_budget_usd"] -= 1
    elif error == "eligibility":
        s = funds[0]["scope"]["scope_id"]
        scope = reg.a.scopes[s]
        reg.a.scopes[s] = scope.model_copy(update={"record": scope.record.model_copy(update={"eligible": 0})})
    elif error == "secondary":
        for m in row["decision_metrics_json"]:
            m["secondary"]["meets_limit"] = False
    elif error == "budget":
        row["unallocated_budget_usd"] += 1
    else:
        row["evidence_refs_json"][0]["source_id"] = "fabricated"
    with pytest.raises(Rejected, match=error):
        validate(row, reg, interpret(q, EMPTY))


def test_failure_isolation(tools, inspector_stub, tmp_path):
    mock = Mock(calls=[])
    mock.chat.side_effect = [ModelError("timeout"), EMPTY, Explanation(focus="volume", caveat="projected")]
    subset = {c: tools.scored[c] for c in ("case_36", "case_54")}
    stats = run(tools, subset, tmp_path, mock, inspector=inspector_stub)
    assert stats == {"processed": 2, "accepted": 1, "fallback": 1}
    assert "timeout" not in (tmp_path / "traces.jsonl").read_text(encoding="utf8")


def test_replay(tools, inspector_stub, tmp_path):
    path = tmp_path / "decisions.csv"
    for n in range(2):
        stats = run(tools, tools.scored, tmp_path, None, inspector=inspector_stub)
        assert stats["processed"] == 500 and not stats.get("fallback")
        if n:
            assert path.read_bytes() == previous
        previous = path.read_bytes()
    with path.open(encoding="utf8", newline="") as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames) == HEADER
        for record in reader:
            assert all(isinstance(json.loads(record[k]), list) for k in HEADER if k.endswith("_json"))
    with pytest.raises(Rejected):
        verify_csv(path, tools.samples)


def test_samples(tools, inspector_stub, tmp_path):
    stats = run(tools, tools.samples, tmp_path, None, inspector=inspector_stub)
    assert stats["processed"] == len(tools.worked)
    assert 0 <= stats["sample_allocation_matches"] <= len(tools.samples)


def test_geo_and_deadlines(tools, inspector_stub):
    q = tools.scored["case_54"]
    hint = Hint(kind="geography", quote="California", mandatory=True)
    a = Analysis(tools, q.case_id)
    rules = interpret(q, Reading(tools=[], constraints=[hint]), a.scopes)
    assert rules[-1].kind == "scope_filter"
    q = tools.scored["case_418"]
    labels = [Hint(kind="ad", quote=word, mandatory=True)
              for word in ("receipt-verified", "eligible", "in-store", "confirmed")]
    reading = Reading(tools=[], constraints=labels)
    rules = interpret(q, reading, brief=tools.get_client_brief(q.campaign_id).record.text)
    assert all(r.kind == "qualification_context" and not r.mandatory for r in rules[-4:])
    for case in ("case_433", "case_459"):
        row, trace = process(tools, tools.scored[case], inspector_stub, None)
        assert trace["status"] != "fallback"
        test = row["comparisons_json"][-1]
        assert len(test["alternatives"]) == 2
        assert test["feasible"] == any(x["fits_budget"] and x["fits_deadline"] and x["fits_inventory"]
                                       for x in test["alternatives"])


@pytest.mark.parametrize(("case", "approved"), [("case_326", "ad_61"), ("case_599", "ad_58"),
                                               ("case_572", "ad_131"), ("case_267", "ad_47"),
                                               ("case_276", "ad_46")])
def test_copy_clearance(tools, inspector_stub, case, approved):
    q = tools.scored[case]
    row, trace = process(tools, q, inspector_stub, None)
    assert trace["status"] == "accepted", trace
    assert {a["ad_variant_id"] for a in row["allocations_json"]} == {approved}
    assert any(c["reasons"] == ("copy does not satisfy placement approval",) for c in trace["candidates"])
    assert any(x["source_id"] == approved for x in row["evidence_refs_json"])


@pytest.mark.parametrize(("case", "ad", "cue"), [
    ("case_126", "ad_199", "original group chat"),
    ("case_127", "ad_196", "Same phones"),
    ("case_228", "ad_198", "This week schedule"),
    ("case_249", "ad_192", "Order ahead in the app"),
    ("case_304", "ad_124", "QuietComfort Headphones"),
    ("case_376", "ad_205", "AU BECS Direct Debit"),
    ("case_394", "ad_193", "Pickup selector"),
    ("case_456", "ad_194", "Quick Share label"),
    ("case_612", "ad_197", "for 4 lines"),
])
def test_release_creative_proof(tools, inspector_stub, case, ad, cue):
    row, trace = process(tools, tools.scored[case], inspector_stub, None)
    assert trace["status"] == "accepted", trace
    assert [item["ad_variant_id"] for item in row["allocations_json"]] == [ad]
    assert cue in row["creative_recommendations_json"][0]["reference"]


def test_live_result_rebuild_preserves_provenance(tools, inspector_stub):
    q = tools.scored["case_37"]
    old = {"case_id": q.case_id, "reading": {"tools": ["creative"], "constraints": []},
           "explanation": {"focus": "efficiency", "caveat": "historical", "evidence": "outcome"},
           "calls": [{"model": MODEL}], "elapsed_seconds": 42}
    row, trace = process(tools, q, inspector_stub, None, previous=old)
    assert row["case_id"] == q.case_id
    assert trace["mode"] == "ollama" and trace["calls"] == old["calls"]
    assert trace["inference_case_seconds"] == 42 and "creative" in trace["tools"]


@pytest.mark.parametrize(("case", "descriptions"), [
    ("case_38", ("stock", "cancellation")),
    ("case_41", ("edit",)),
    ("case_43", ("commit", "proven", "unproven", "Fold8")),
    ("case_44", ("ad_50", "ad_51")),
    ("case_47", ("single",)),
    ("case_60", ("invalid campaign-code rate",)),
    ("case_70", ("commit", "proven", "unproven", "option")),
])
def test_live_ad_descriptions_preserve_deterministic_limits(tools, inspector_stub, case, descriptions):
    q = tools.scored[case]
    old = {"case_id": case, "reading": {"tools": [], "constraints": [
        {"kind": "ad", "quote": quote, "mandatory": True} for quote in descriptions]},
        "calls": [], "elapsed_seconds": 1}
    baseline, _ = process(tools, q, inspector_stub, None)
    row, trace = process(tools, q, inspector_stub, None, previous=old)
    assert trace["status"] == "accepted", trace
    assert row["allocations_json"] == baseline["allocations_json"]


def test_crossing_caps_require_reallocation(request_row):
    q = request_row.model_copy(update={"question":
        "The shared cap covers ad_01 and ad_02 together. "
        "The shared cap published and effective on 2026-04-01 is $40."})
    scopes = {s: Mock(record=Mock(max_spend_usd=D(40))) for s in ("scope_01", "scope_02")}
    scores = {("scope_01", "ad_01"): 10, ("scope_01", "ad_03"): 9, ("scope_02", "ad_02"): 8}
    options = {k: Candidate(k, D(40), D(s), None, {}, ()) for k, s in scores.items()}
    assert optimize(q, scopes, options, interpret(q, EMPTY)) == {
        ("scope_01", "ad_03"): D(40), ("scope_02", "ad_02"): D(40)}


def test_contradictory_signed_cap_holds(request_row):
    q = request_row.model_copy(update={"question":
        "The shared cap covers ad_01 and ad_02 together. "
        "The shared cap published and effective on 2026-04-01 was $40. "
        "The shared cap published and effective on 2026-04-01 is $80."})
    rules = interpret(q, EMPTY)
    assert any(r.kind == "shared_cap" and r.confidence == "unresolved" for r in rules)
    assert optimize(q, {}, {}, rules) == {}


def test_checkpoint_resume_after_interrupt(tools, inspector_stub, tmp_path, monkeypatch):
    module = "marketing.agent.orchestrator.process"
    subset = {k: tools.scored[k] for k in ("case_36", "case_54")}
    with monkeypatch.context() as patch:
        def interrupted(tools, q, inspector, client, native):
            if q.case_id == "case_54":
                raise KeyboardInterrupt
            return process(tools, q, inspector, client, native)
        patch.setattr(module, interrupted)
        with pytest.raises(KeyboardInterrupt):
            run(tools, subset, tmp_path, None, inspector=inspector_stub, checkpoint="fixture")
    first = json.loads((tmp_path / "checkpoint/case_36.json").read_text(encoding="utf8"))
    stats = run(tools, subset, tmp_path, None, inspector=inspector_stub, checkpoint="fixture")
    assert stats == {"processed": 2, "accepted": 2, "resumed": 1}
    assert json.loads((tmp_path / "traces.jsonl").read_text(encoding="utf8").splitlines()[0]) == first["trace"]
    with pytest.raises(ValueError, match="changed"):
        run(tools, subset, tmp_path, None, inspector=inspector_stub, checkpoint="other")


def test_unavailable_ollama(monkeypatch):
    connection = Mock(side_effect=ConnectionRefusedError)
    monkeypatch.setattr("marketing.agent.ollama_client.HTTPConnection", connection)
    # Connection errors normally occur on request; the constructor also must fail closed.
    with pytest.raises(ConnectionRefusedError):
        Ollama()


def test_explanation_failure_preserves_plan(tools, inspector_stub):
    q = tools.scored["case_36"]
    model = Mock(calls=[])
    model.chat.side_effect = [EMPTY, ModelError("explanation unavailable")]
    original, _ = process(tools, q, inspector_stub, None)
    actual, trace = process(tools, q, inspector_stub, model)
    assert trace["explanation_status"] == "unavailable"
    assert actual == original


@pytest.mark.parametrize(("case", "kind", "quotes"), [
    ("case_145", "ad", ("air_monarch_iv",)),
    ("case_442", "ad", ("ad_13", "ad_12", "bundle")),
])
def test_live_descriptions_preserve_signed_plan(tools, inspector_stub, case, kind, quotes):
    q = tools.scored[case]
    hints = [Hint(kind=kind, quote=quote, mandatory=True) for quote in quotes]
    if case == "case_145":
        hints.append(Hint(kind="geography", quote="california", mandatory=True))
    model = Mock(calls=[])
    model.chat.side_effect = [Reading(tools=[], constraints=hints), ModelError("unavailable")]
    expected, _ = process(tools, q, inspector_stub, None)
    actual, trace = process(tools, q, inspector_stub, model)
    assert trace["status"] == "accepted", trace
    assert actual["allocations_json"] == expected["allocations_json"]


def test_validator_rejects_shared_cap(tools, inspector_stub):
    q = tools.scored["case_82"]
    reg = Registry(tools, Analysis(tools, q.case_id), inspector_stub)
    reg.required()
    row, _ = process(tools, q, inspector_stub, None)
    rules = [r.model_copy(update={"value": "0"}) if r.kind == "shared_cap" else r
             for r in interpret(q, EMPTY)]
    with pytest.raises(Rejected, match="shared cap"):
        validate(row, reg, rules)
