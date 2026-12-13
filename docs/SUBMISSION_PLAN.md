# Phase 5 submission plan

The challenge uses three uploads at the repository root. The final output and code bundle use the verified mixed-inference run described in the [live execution report](FINAL_LIVE_EXECUTION.md). The [independent audit](FINAL_OUTPUT_AUDIT.md), [package manifest](SUBMISSION_PACKAGE_MANIFEST.md), and [readiness report](FINAL_SUBMISSION_READINESS.md) record the verification results.

## code.zip

Include the runnable code, dependency declarations, reproduction README, per-case evaluation, usage report and scored runtime traces. The 500 stored runtime traces distinguish complete Ollama results and deterministic fallback. The corpus is supplied separately by the challenge and omitted from the archive. See the manifest for the complete file list.

## output.csv

Generate with `code/finalize.py` using the released dataset and saved inference evidence. The command writes the eight-column CSV directly through the agent. Repeat the standard-library audit and trace evaluator whenever the CSV changes.

## chat_transcript.zip

Include `log.txt` and `agent-trace.zip` at the ZIP root. The inner ZIP contains genuine closed Codex exports under `agent-trace/codex/`. After the Phase 5 session closes, add its complete rollout from the Codex sessions directory, review its contents for secrets, repack with Python `zipfile`, and refresh the manifest hash. The manifest identifies the current export gap.

Keep generated uploads, logs, extracted files and staged traces outside Git. When all required exports are available, follow the manual or MCP-assisted path in [SUBMISSION.md](../SUBMISSION.md).
