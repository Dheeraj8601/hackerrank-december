# Phase 5 package manifest

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `code.zip` | 335,071 | `2c646ab0781353aa81d80945056727ad07320eb88a246953e0a9132f9d090544` |
| `output.csv` | 2,781,769 | `4d1d22b63eecb921fddf566312a9ae0ef26c24715d0a8d80a0eca3c7a9bb88ca` |
| `chat_transcript.zip` | 2,027,685 | `0dd62fa0e84f8f2c7757803e4a4de8b47d09cdb7fffe9b0c604033a11fc788b5` |

`output.csv` contains 500 data records and a header. The two root entries in `chat_transcript.zip` are `log.txt` and `agent-trace.zip`. Both outer ZIPs and the inner ZIP passed the Python `zipfile` CRC check. The inner ZIP stores the two closed rollouts under `agent-trace/codex/`. Staged records were parsed as JSONL and scanned for credentials and personal data. The archive log includes the redaction counts. The active Phase 5 rollout is pending completion and export. Unrelated December 10 rollouts were excluded by checkout path.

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
