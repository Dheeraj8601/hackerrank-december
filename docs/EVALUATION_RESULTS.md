# Phase 4 evaluation results

The final deterministic run generated 500 distinct scored records and 37 sample records. The output matched the exact eight-column release header. CSV verification checked UTF-8 and LF, JSON arrays of objects, placement uniqueness, case coverage and cent reconciliation. No processing fallback or allocation rejection was recorded in the deterministic replay.

| Objective | Funded before → after | Full holds before → after | Unallocated before → after |
| --- | ---: | ---: | ---: |
| Cost per outcome | 371 → 374 | 47 → 44 | $12,190 → $11,800 |
| Maximum confirmed outcomes | 28 → 28 | 2 → 2 | $632 → $632 |
| Net value | 47 → 47 | 5 → 5 | $1,119 → $1,119 |
| Total | 446 → 449 | 54 → 51 | $13,941 → $13,551 |

Three placement approvals were recovered and the plan changed only for `case_326`, `case_572`, and `case_599`. These added $390 in supported spending. Total recommended spend was $56,585 across 538 placement lines. All 37 worked samples matched on allocations and balances. See the [sample comparison](SAMPLE_EVALUATION.md) for metrics, evidence, rationale and creative differences.

| Set | Local pass | Manual review | Local fail |
| --- | ---: | ---: | ---: |
| Scored | 203 | 297 | 0 |
| Worked samples | 24 | 13 | 0 |

The [standalone evaluator](../code/evaluation/main.py) reads persisted CSV and traces, reconstructs case-scoped evidence as of each cutoff, and runs without the agent's allocation optimizer. It checks source IDs and details, the retrieval steps, settled and projected fields, scope and ad caps, shared budgets, secondary compliance, and comparison and test feasibility. Per-case reports are in each run directory as `evaluation.md`. Creative specificity, narrative relevance and visual clearance still receive manual review. Constraint interpretation and some calculation and rendering functions are shared with the agent. The evaluator can catch persisted-output corruption and inconsistent calculation inputs. It can miss a defect common to the agent and evaluator. The released evaluator entry point had no reference scoring logic. These counts are local results.

## Optimizer

Cost per outcome prioritizes historical qualifying outcomes per media dollar, the inverse of historical cost per outcome. Net value requires applicable contribution terms, subtracts specified incentives and media, and ranks positive contribution. The whole-order reservation path floors expected units before valuing them. Maximum confirmed outcomes uses settled qualifying yields for the divisible model and distinguishes explicit booking projections from historical counts. Zero or unusable evidence cannot qualify a placement.

The previous greedy algorithm could leave value unrealized when a scope cap intersected the shared ad cap. A regression fixture demonstrates a 40-dollar shared group spanning two markets. Funding the highest single rate first scores 400 and blocks both remaining entries. Moving the spend to the two next best entries scores 680 at the available capacity. The residual flow path performs that reassignment. Independent or nested caps retain the ordinary greedy path. Signed bundle choices continue to enumerate whole offers and now check combined scope spending before selecting an offer. Advertisement caps, cent rounding and secondary limits still apply.

The planner supports a single shared ad group and distinct scope caps. The general case of multiple overlapping groups, mixed divisible and fixed contracts, and nonlinear yield curves would need additional modeling. Post-rollout results are uncertain. Automatic validation does not certify global optimality under an unmodeled contract.

## Performance

A cold-cache replay without simultaneous inference took 21.14 seconds end to end, including 1.60 seconds to load sources and the time to serialize and validate output. The mean case time was 38.4 ms. The slowest case was `case_71` at 6.57 seconds. Media inspection took 18.07 seconds across 763 lookups, including 698 cache hits and 65 distinct decoded assets. The Python process peaked at 95.2 MiB working set. The concurrently measured run took 190.07 seconds while Ollama and other checks competed for CPU. Media decode remained the largest replay cost. The existing cache was retained. See the [live measurements](LIVE_AGENT_EVALUATION.md) for inference.

## Reproduction

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe code/main.py --replay --directory .runs/phase4/final/scored
.\.venv\Scripts\python.exe code/evaluation/main.py .runs/phase4/final/scored
.\.venv\Scripts\python.exe code/main.py --replay --samples --directory .runs/phase4/final/samples
.\.venv\Scripts\python.exe code/evaluation/main.py .runs/phase4/final/samples --samples
```

The suite passed 90 tests, including 31 unit and 59 integration tests. Earlier tests passed alongside regressions for intersecting limits, signed-copy clearance, conflicting cap revisions, interruption and resume, local model availability, and descriptive model hints. Existing tests cover malformed responses, wrong model identity, bounded timeout, tool arguments and iteration limits, unavailable evidence, financial gaps, validation failures and repeated deterministic CSV bytes.
