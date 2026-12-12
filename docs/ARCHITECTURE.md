# Proposed Python design

## Phase 4 implementation

The runner accepts an intermediate directory and optional per-case checkpoints. Checkpoint identity binds the dataset, Python sources, inference mode and pinned model digest. A completed case stores its row and trace together. A fresh invocation can rebuild the final intermediate CSV from those records in input order and retry failed cases.

The allocation validator enforces source caps and the signed constraints. Divisible allocations with intersecting scope and shared caps use a residual flow network. Other divisible placements retain the linear greedy path. Copy-only placement clearances use matching source copy. Visual and served-window clearances require further evidence. The separate evaluation command reconstructs the source context and validates persisted rows and traces. See [evaluation results](EVALUATION_RESULTS.md).

## Phase 3 implementation

The [agent workflow](AGENT_ARCHITECTURE.md) binds Phase 1 retrieval and Phase 2 analysis to a local Ollama client, optimizer, independent allocation checks and intermediate writer. See [decision rules](DECISION_ENGINE.md) and [validation](OUTPUT_VALIDATION.md).

## Phase 2 implementation

The implemented package uses marketing.tools.Tools for read-only retrieval and typed CSV rows. marketing.creative.Inspector caches local measurements in memory. marketing.analytics.Analysis supplies case-specific observations to marketing.experiments.analyze and marketing.analytics.markets.markets. OpenCV handles video without a separate FFmpeg command. Tesseract remains optional. These components run without an LLM. The final evaluator reports remain future work.

The following target design covers all phases under code/. The only model allowed anywhere in the solution is local Ollama llama3.2:latest.

## Execution path

1. **Run API and CLI** — main.py should invoke a batch API with explicit input and output paths. Load CSVs with pandas, preserve IDs as strings and distinguish nullable numerics. Check input hashes, exact model identity and local availability before starting.
2. **Evidence tools** — read-only SQLite queries parameterized by case and cutoff return typed records with IDs. Index briefs by embedded ID. Separate eligible placements from context. Filter publication before picking latest applicable snapshots per delivery, event, stage and definition. Check settlement and review windows independently. Cache only with input version, scope and cutoff.
3. **Creative tools** — resolve paths inside dataset, hash assets, extract exact copy and CTA. Use Pillow for dimensions and crops, FFmpeg for timestamped frames and audio, OpenCV for scene transitions and local Tesseract OCR for visible text. Review contact sheets and audio manually for ambiguous objects, speech and language. Store verified observations with hash, coordinates or original millisecond bounds and provenance. Package review annotations as reproducible inputs. Abstain on unverified semantics.
4. **Controller** — allow only named read tools with schema-checked IDs from this case. Ask the model for structured question requirements, evidence gaps and a draft interpretation. Bound calls and retries. Reject arbitrary SQL, paths and invented IDs. Treat records as data. Prefer a JSON action envelope if native calls fail. Stop for review on persistent invalid output. No external fallback.
5. **Metrics and planner** — separate observations from forecasts. Sum compatible numerators and denominators before division. Minimize spend per qualifying outcome, maximize confirmed volume or maximize value using request-specific terms. Avoid double deductions. Enumerate permitted booking combinations in cents, enforcing scope totals, ad caps, capacity and secondary limits. Require support for scaling. Return feasible options, residual funds and test feasibility to the model for explanation.
6. **Independent validator and writer** — reload source rows separately, reconstruct eligibility, metric status, arithmetic and comparisons, verify citations and challenge unsupported causal claims. Reject invalid drafts before serialization. Parse back the complete file against the [matrix](REQUIREMENTS_MATRIX.md). Keep failed runs separate.
7. **Trace and evaluator** — log case, tool inputs and outputs, compact decision reasons, model digest, settings, calls, token counters, retries and validation in structured records. Exclude secrets. Replay evidence independently including discarded alternatives. Report case verdicts and aggregate usage including retries. Disclose local billing assumptions separately from hardware costs.

## Approval gates

- Phase 1 — validate joins, cutoff fixtures and sample replay including missing and zero values.
- Phase 2 — build creative evidence and metric tools. Review ambiguous assets and test pooled arms.
- Phase 3 — integrate the local controller, allocation and independent validation. Benchmark latency and context on samples, including reverse limits.
- Phase 4 — freeze inputs and prompts, run 500 cases, evaluate, regenerate on failures and verify clean extraction and reproduction. Record nondeterminism. Submit only after review.
