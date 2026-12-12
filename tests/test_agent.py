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
