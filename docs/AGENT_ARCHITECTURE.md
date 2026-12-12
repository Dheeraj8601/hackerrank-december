# Phase 3 local agent

Run from the checkout root using the Phase 1 Python 3.12 environment with code/requirements.txt installed. The default requires Ollama. All outputs here are intermediate.

```powershell
python code/main.py --case case_54
python code/main.py --samples
python code/main.py
python code/main.py --replay
python code/main.py --replay --samples
```

The API is marketing.agent.orchestrator.run(tools, requests, directory, client). Pass Ollama() for inference. An explicit None is deterministic replay for engineering tests only. The CLI uses .runs/live or .runs/replay and a case, samples or scored subdirectory. Preserve a run before repeating the same invocation, which replaces its intermediate CSV and JSONL. Never use a replay as the scored agent submission.

## Inference boundary

Ollama uses HTTPConnection to 127.0.0.1:11434 without proxies or redirects. Startup verifies the exact llama3.2:latest name and pinned release digest in /api/tags. Each /api/chat result must identify the same model and finish. A missing model aborts startup. Transport and decoding errors allow one retry with a 90-second timeout per attempt. Failed case calls produce a recorded hold. No automatic fallback model or inference service.

Use a 4096-token context, 240 generated tokens, seed 42 and temperature zero. A 6000-character input guard is a heuristic, not a tokenizer. Send one request with its structured fields for Reading, followed by a compact proposal and evidence summary for Explanation. Pydantic restricts both responses. Only allowlisted labels select verified explanatory clauses. No financial output is accepted from the model.

## Tool contracts

The four optional registry operations take an empty object. The host binds case and cutoff. markets returns compatible scope pairs, experiments reports arm-analysis limitations, creative inspects assets and video windows, peers retrieves separate benchmark context. Results are cached by tool within the case. The registry also runs mandatory checks when indicated by the request or retrieved records. The default uses structured tool selection. With --native, allow up to two native rounds of four calls each before the structured reading. Persistent calls hit the iteration limit. Never dispatch arbitrary code, identifiers or file paths from a model.

Reuse Tools, Analysis and Inspector. The client call ledger records returned model and token counts without raw prompts, environment or authorization material. A JSONL trace records tool summaries, source IDs, constraint citations, candidate exclusions, model labels, case status and sanitized errors. These traces support development. Final evaluator verdicts and cost accounting are still pending.
