# Campaign allocation agent

Use Python 3.12 and install the declared dependencies with `python -m pip install -r requirements.txt`. Supply the unchanged HackerRank kickoff `dataset/` separately. Run the following command from the extracted archive to regenerate the mixed-inference submission. Set the two output paths to unused or replaceable files.

```powershell
python finalize.py --dataset /path/to/dataset --output output.csv --trace-output reproduction/traces.jsonl --reuse-traces evaluation/traces.jsonl --allow-replay
```

The reproduction uses saved readings from the digest-verified local Ollama model where complete. Remaining requests use deterministic evidence retrieval and interpretation. Both paths recompute each allocation from the supplied release. See `evaluation/usage_report.md` for model provenance, fallback coverage and cost. Fresh runs can be made through `main.py --dataset /path/to/dataset --directory /path/to/run --checkpoint`. It uses only the pinned Llama 3.2 model and can take several hours on a CPU. Structured model responses can vary across installations. `--replay` exercises the deterministic path without loading Ollama.

The planner joins scope, delivery and settled primary and secondary reports at the request cutoff. Applicable creative clearance can use exact catalog copy or a reviewed media cue bound to the asset hash and, when required, its served window. Metrics and spend calculations are deterministic. The agent compares eligible allocations under the requested objective and uses completed comparisons at the full-arm level unless the test isolates a creative change. Proposed tests are separate from rollout spending.

Run the trace evaluator and the standard-library audit against the regenerated output.

```powershell
python evaluation/main.py reproduction --dataset /path/to/dataset --output output.csv
python evaluation/independent.py /path/to/dataset output.csv
```

The trace evaluator checks evidence, comparisons and constraints. Its REVIEW verdicts identify cases that still require human assessment of creative and explanation specificity. The second audit reads the release databases and validates CSV records, citations, metrics, budget and placement constraints without importing the agent. Both results are local.
