# Phase 5 package manifest

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `code.zip` | 335,071 | `2c646ab0781353aa81d80945056727ad07320eb88a246953e0a9132f9d090544` |
| `output.csv` | 2,781,769 | `4d1d22b63eecb921fddf566312a9ae0ef26c24715d0a8d80a0eca3c7a9bb88ca` |
| `chat_transcript.zip` | 3,036,166 | `82eade87daf6b5b4584c1463c1fb9e28b0e9623502274406b2797a65002f991e` |

`output.csv` contains the exact eight-column header, 500 unique scored case IDs, and valid JSON arrays of objects in all five JSON columns. Its hash and the code ZIP hash matched the previous manifest. The two root entries in `chat_transcript.zip` are `log.txt` and `agent-trace.zip`. Both outer ZIPs and the inner ZIP passed the Python `zipfile` CRC check. The inner ZIP contains three genuine Codex exports under `agent-trace/codex/`. The two previously archived exports retained their original packaged bytes. All three JSONL files parsed successfully and passed the credential pattern scan. The development log records the redactions.

The Phase 5 export matches the checkout path and Codex session ID. It preserves the original records through the completion of the publication turn at `2026-12-13T02:32:08.706Z`. Codex later appended the packaging turn to the same file. That turn is recorded in `log.txt` and excluded from the completed rollout export. Unrelated December 10 rollouts were excluded by checkout path.

## Code archive contents

The archive ships the runnable source, prompts and local runtime settings in source, dependencies, README with a reproduction command, one evaluator verdict per case, 500 scored traces and the usage report. The required external inputs are the original kickoff `dataset/`.

- `README.md`
- `evaluation/evaluation.md`
- `evaluation/independent.py`
- `evaluation/main.py`
- `evaluation/traces.jsonl`
- `evaluation/usage_report.md`
- `finalize.py`
- `main.py`
- `marketing/__init__.py`
- `marketing/agent/__init__.py`
- `marketing/agent/constraints.py`
- `marketing/agent/ollama_client.py`
- `marketing/agent/orchestrator.py`
- `marketing/agent/reasoning.py`
- `marketing/agent/tool_registry.py`
- `marketing/analytics/__init__.py`
- `marketing/analytics/markets.py`
- `marketing/creative/__init__.py`
- `marketing/creative/clearance.py`
- `marketing/creative/verified.py`
- `marketing/evaluation/__init__.py`
- `marketing/experiments/__init__.py`
- `marketing/loaders.py`
- `marketing/media.py`
- `marketing/models.py`
- `marketing/optimization/__init__.py`
- `marketing/tools.py`
- `requirements.txt`

Excluded paths include the supplied `dataset/` and original corpus, `.venv/`, `venv/`, `node_modules/`, Python and pytest caches, build products, Git data, local environment and credential files, checkpoints, development staging, temporary logs and intermediate CSVs. The included scored runtime trace is the one used for final output reproduction.

A fresh extraction regenerated the exact CSV bytes using the supplied external data and archived traces. The packaged evaluator and independent financial audit both completed. The packaged `main.py` replay entry point completed for case_249. Package extraction verified at `2026-12-13T07:40:42.8367799+05:30`. The archives use an ordered file list and fixed ZIP timestamps for identical staged bytes.

## Genuine Codex rollout inventory

| Session JSONL | Structured records | Redactions |
| --- | ---: | ---: |
| `rollout-2026-12-12T18-25-02-01a26a52-33f2-77e0-81cc-2f559d09ce7a.jsonl` | 1,381 | 453 |
| `rollout-2026-12-12T22-43-09-01a26b3e-845a-72e0-8bb6-adeea9750e10.jsonl` | 1,050 | 163 |
| `rollout-2026-12-13T07-05-42-01a26d0a-9dc9-7950-9ab2-821311c5b037.jsonl` | 1,546 | 208 |
