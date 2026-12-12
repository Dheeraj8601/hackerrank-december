# Intermediate output verification

The runner writes decisions.csv and traces.jsonl under .runs/. The header comes from WorkedPlan and matches the dataset/output.csv template.

```csv
case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale
```

The evaluation module rechecks the plan using the scoped source rows and Phase 2 calculations, without calling the optimizer. It verifies identities, nonnegative finite cents, scope totals, latest pair clearance, capacity, relevant mandatory rules, positive objective support, secondary compliance, fixed offers and matching evidence IDs. The bundle branch uses explicit projected rates. The evaluator shares the constraint parser and metric engine, so it cannot independently detect every interpretation or measurement error.

Invalid proposals are rejected. An exception yields no allocations, a full residual, a case citation and review rationale. The trace distinguishes accepted, insufficient and fallback outcomes. A Rejected code identifies validation failures. These are development checks. Row structure and record IDs cannot certify every natural-language claim or global optimality.

Write UTF-8 LF CSV with compact JSON arrays. Read it back using strict CSV parsing and verify the exact order and coverage of the requested IDs, array shapes, numeric validity, duplicate placements and dollar reconciliation. Any file-level mismatch raises an error. Sample comparison uses scope/ad amounts independent of row ordering, only after generating decisions. Agreement does not establish correctness of all other output fields.

```powershell
python -m pytest -v
python -m pytest -q -m integration
python -m pytest -q -m "not integration"
python code/main.py --replay
python code/main.py --replay --samples
```

Tests use mocked inference and a stub for large media replay. The separate CLI replay processes actual assets. The archive test repeats scoring in input order and compares the CSV bytes. Reproducibility of live inference depends on the runtime and hardware.
