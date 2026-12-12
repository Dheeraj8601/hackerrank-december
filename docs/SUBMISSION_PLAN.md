# Release checklist for later phases

Phase 4 output stays under `.runs/phase4/`. The [local evaluation](EVALUATION_RESULTS.md) and [live results](LIVE_AGENT_EVALUATION.md) identify outstanding checks before the final generating run. Before packaging, complete the full live run and review the flagged creative, comparison and evidence cases. Preserve its matched decisions, traces, verdicts and token usage together. Export this Codex session after it closes.

Phase 3 includes main.py and marketing/agent, marketing/optimization and marketing/evaluation. The [intermediate runner](AGENT_ARCHITECTURE.md) writes to .runs/. Exclude this development directory and replay traces. Capture real scored traces, usage and verdicts from the final generating run. Keep closed Codex exports separate from runtime traces.

Phase 2 adds marketing/creative, marketing/analytics and marketing/experiments under code/. Include these sources and the updated requirements.txt. Reinstall OpenCV headless from the manifest on the reproduction machine. Keep decoded frames, inspection caches and installed binaries outside the ZIP. Document any optional Tesseract executable and language packs used for a scored run.

No submission artifacts are produced by Phase 1. Follow [SUBMISSION.md](../SUBMISSION.md) and [trace instructions](../agent_trace_instructions.md). Prepare exactly three uploads at repository root.

## code.zip

Stage the contents of code/ in a fresh submission-stage/ with main.py directly at archive root. Include marketing/, runtime and evaluator code, prompts, configuration templates, dependencies, README with setup and one reproduction command, scored runtime traces, evaluation/evaluation.md with a reasoned verdict for every scored case and evaluation/usage_report.md for the generating run. Report model, provider, calls, input/output tokens, totals, cost assumptions and per-request averages. Explain comparison handling, evaluation and nondeterminism. Final reports are still pending.

Exclude dataset/, data corpus, local environments, installed dependencies, node_modules, caches, build output, editor files, Git metadata, secrets and generated or nested archives. Archive the clean staging contents. List and test the ZIP, extract to a clean directory and reproduce with external kickoff inputs.

## output.csv

Generate at checkout root through the completed solution API. Verify this exact header against dataset/output.csv.

```csv
case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale
```

Parse UTF-8 LF CSV. Require 500 unique scored IDs matching the release. Check compact single-line arrays of objects, [] for empty, null for pending and numeric zero for observed zero. Check citations, budgets and constraints. Fix the producer and rerun on failure. Never patch generated rows.

## chat_transcript.zip

Keep appending dated turns to root log.txt. Finish each contributing session before copying genuine rollout-*.jsonl files from dated folders under %USERPROFILE%\.codex\sessions or configured CODEX_HOME/sessions. Match checkout, dates and session IDs, include associated work and preserve original structure. Stage only relevant copies under agent-trace/codex/. Review prompts, outputs, tool arguments and attachments. Remove credentials, cookies, personal data and unrelated history from staged copies. Exclude auth.json and settings. Record redactions and missing history in log.txt.

Run later from root on fresh paths:

```powershell
python -m zipfile -c agent-trace.zip agent-trace/
python -m zipfile -l agent-trace.zip
python -m zipfile -t agent-trace.zip
python -m zipfile -c chat_transcript.zip log.txt agent-trace.zip
python -m zipfile -l chat_transcript.zip
python -m zipfile -t chat_transcript.zip
```

Verify exports open and the outer root contains exactly log.txt and agent-trace.zip. Keep both archives and log out of Git. Review live requirements and warnings before manual or MCP-assisted upload.
