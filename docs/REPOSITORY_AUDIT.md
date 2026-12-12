# Phase 0 audit · 12 December 2026

Clean main began at 44cc3a7 (dataset update), tracking upstream/main. Earlier history includes 20b20e6 removing gitignore and 4c9afd4 aligning submission documentation. Fetch and ref inspection found no advertised origin refs or independent initial commit. Use explicit origin/main tracking after first push. Never push upstream. If origin gains independent history, fetch and inspect both roots, reconcile on a review branch with a history-preserving merge and review conflicts before normal push.

- origin — https://github.com/Dheeraj8601/hackerrank-orchestrate-december26.git
- upstream — https://github.com/interviewstreet/hackerrank-orchestrate-december26.git

README.md and problem_statement.md define the campaign task. AGENTS.md governs logging and run checks. SUBMISSION.md and agent_trace_instructions.md govern packaging. Both Downloads inputs matched their repository counterparts after newline normalization despite different byte hashes. See [data](DATASET_ANALYSIS.md), [requirements](REQUIREMENTS_MATRIX.md) and [design](ARCHITECTURE.md).

code/main.py, code/evaluation/main.py, evaluation.md and usage_report.md in that evaluation directory are empty starters. No runnable agent, evaluator or dependency manifest was supplied. Python reported 3.15.2. ffprobe was absent from PATH. Verify dependency compatibility before implementation.

## Local model probe

ollama list and show identified llama3.2:latest a80c4f17acd5, 2.0 GB, 3.2B Q4_K_M, embedding width 3072, advertised context 131072, completion and tools only. No vision. GET http://127.0.0.1:11434/api/version returned 0.40.21. Two nonstreaming /api/chat probes at temperature zero returned schema-constrained {"n":7} and a native lookup call with integer n=7. No function executed. ollama ps showed 4096 context, 2.6 GB and 100% CPU placement. Budget for that smaller context. Full-run speed and multi-step reliability remain untested.

## Development archive checklist

1. Append UTF-8 LF session starts and dated turns to root log.txt per AGENTS.md. Keep generated files untracked. Finish all planning, coding, debugging and review sessions including this one before export.
2. Create fresh agent-trace/ with a folder per tool. Match dated rollout-*.jsonl under %USERPROFILE%\.codex\sessions or CODEX_HOME/sessions by checkout, session ID, time and content. Copy selected originals into agent-trace/codex/ with relevant associated and subagent files, preserving structure and tool outputs.
3. Other supported sources include Claude Code project JSONL, Antigravity brain conversation logs, OpenCode per-session JSON exports and other hosted or readable exports. Include only tools used. Document gaps, readable-only exports, omissions and redactions in log.txt.
4. Review staged copies including arguments, results, images and attachments. Redact personal data, keys, passwords, tokens and cookies. Exclude auth.json, config.toml, settings, credential stores, whole app directories and unrelated history.
5. From root run the following on fresh paths. Confirm inner members under agent-trace/codex/ for Codex, exactly two outer root entries and readable contents.

```powershell
python -m zipfile -c agent-trace.zip agent-trace/
python -m zipfile -l agent-trace.zip
python -m zipfile -t agent-trace.zip
python -m zipfile -c chat_transcript.zip log.txt agent-trace.zip
python -m zipfile -l chat_transcript.zip
python -m zipfile -t chat_transcript.zip
```

## Solution archive

Stage code/ contents directly at code.zip root including runnable tools, prompts, evaluator, configuration templates, dependencies manifest, scored runtime traces and both evaluation reports. Include README setup, one reproduction command, comparison and evaluator logic, costs and nondeterminism. Exclude dataset, installed dependencies, caches, builds, editor and Git files, secrets and nested archives. Inspect, extract cleanly and reproduce with supplied inputs. Check live slots and deadlines before manual browser or optional MCP upload of all three files. Review warnings and interview instructions.
