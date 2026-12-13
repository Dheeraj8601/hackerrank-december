"""Generate the scored CSV from current evidence and verified cached model traces."""
import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from marketing.agent.ollama_client import DIGEST, MODEL
from marketing.agent.orchestrator import process
from marketing.creative import Inspector
from marketing.evaluation import verify_csv, write_csv
from marketing.tools import Tools


def cached_traces(checkpoint, source_signature):
    manifest = json.loads((checkpoint / "manifest.json").read_text(encoding="utf8"))
    if manifest != dict(signature=source_signature, model=[MODEL, DIGEST], native=False):
        raise ValueError("checkpoint manifest differs from the verified source run")
    for path in sorted(checkpoint.glob("case_*.json")):
        stored = json.loads(path.read_text(encoding="utf8"))
        if stored["row"]["case_id"] != path.stem or stored["trace"]["case_id"] != path.stem:
            raise ValueError(f"{path.name}: checkpoint case mismatch")
        yield stored["trace"]


def complete(trace):
    calls = trace.get("calls", [])
    return (trace.get("mode") == "ollama" and trace.get("status") in {"accepted", "insufficient"}
            and trace.get("explanation") is not None and len(calls) == 2
            and all(call.get("model") == MODEL and call.get("done_reason") == "stop"
                    and type(call.get("prompt_eval_count")) is int
                    and type(call.get("eval_count")) is int
                    and call["prompt_eval_count"] > 0 and call["eval_count"] > 0 for call in calls))


def generate(dataset, output, trace_path, previous, attempts, allow_replay):
    tools = Tools(dataset)
    inspector = Inspector(dataset)
    reused = {}
    for trace in previous:
        case = trace["case_id"]
        if case not in tools.scored or case in reused:
            raise ValueError(f"{case}: unknown or duplicate checkpoint")
        reused[case] = trace
    missing = tools.scored.keys() - {case for case, trace in reused.items() if complete(trace)}
    if missing and not allow_replay:
        raise ValueError(f"{len(missing)} scored cases have incomplete inference")
    rows, traces = [], []
    for case, request in tools.scored.items():
        old = reused.get(case) if case not in missing else None
        row, trace = process(tools, request, inspector, None, previous=old)
        if trace["status"] == "fallback":
            raise ValueError(f"{case}: final decision processing failed ({trace.get('error')}, "
                             f"{trace.get('rejection')})")
        trace["inference_status"] = "verified_cached_live" if old else "deterministic_fallback"
        if not old and (case in attempts or case in reused):
            trace["prior_attempt"] = attempts.get(case) or reused[case]
        rows.append(row)
        traces.append(trace)
    output.parent.mkdir(parents=True, exist_ok=True)
    trace_path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as staging:
        temporary = Path(staging) / "output.csv"
        write_csv(temporary, rows)
        verify_csv(temporary, tools.scored)
        temporary.replace(output)
    with trace_path.open("w", encoding="utf8", newline="\n") as stream:
        for trace in traces:
            stream.write(json.dumps(trace, ensure_ascii=False, allow_nan=False) + "\n")
    return dict(Counter(trace["inference_status"] for trace in traces))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trace-output", type=Path, required=True)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--checkpoint", type=Path)
    source.add_argument("--reuse-traces", type=Path)
    parser.add_argument("--source-signature")
    parser.add_argument("--attempts", type=Path)
    parser.add_argument("--allow-replay", action="store_true")
    args = parser.parse_args()
    previous = []
    attempts = {}
    if args.checkpoint:
        if not args.source_signature:
            parser.error("--checkpoint requires --source-signature")
        previous = list(cached_traces(args.checkpoint, args.source_signature))
    if args.reuse_traces:
        records = [json.loads(line) for line in args.reuse_traces.read_text(encoding="utf8").splitlines()]
        previous = [trace for trace in records if trace["inference_status"] == "verified_cached_live"]
        attempts = {trace["case_id"]: trace["prior_attempt"] for trace in records if "prior_attempt" in trace}
    if args.attempts:
        for line in args.attempts.read_text(encoding="utf8").splitlines():
            trace = json.loads(line)
            attempts[trace["case_id"]] = trace
    print(generate(args.dataset, args.output, args.trace_output, previous, attempts, args.allow_replay))


if __name__ == "__main__":
    main()
