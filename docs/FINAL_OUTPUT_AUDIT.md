# Final output audit

`output.csv` contains 500 parsed data records and exactly eight columns. The header is

```csv
case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale
```

- Record checks passed for UTF-8, LF line endings, strict CSV parsing, exact scored case ID set and unique rows. All five JSON columns parse as arrays of objects with the contract fields.
- The standard-library audit parsed the release CSV and read each SQLite database independently from the planner. It reconciled $70,136.00 of budget across 460 funded cases, 40 held cases and 549 positive placement lines. Allocated **$58,120.00**. Unallocated **$12,016.00**.
- The separate audit verified currency precision, placement uniqueness, scope and campaign eligibility, scope and ad caps, shared cap revisions, full and indivisible bookings, fixed bundle prices and projected counts, signed whole-order contribution where applicable, historical inputs, secondary limits and report availability at the cutoff. It checked resolvable, cutoff-available citations and evidence for completed comparison arms.
- The local trace evaluator reported **200 PASS, 300 REVIEW, 0 FAIL**. REVIEW requires judgment about creative specificity, narrative relevance or placement clearance. The trace evaluator reconstructs source evidence and shares the release rules and comparison renderer. The independent audit covers mechanical and numerical integrity and does not establish the semantic completeness of every narrative or the official score.
- All 37 samples were processed independently. **37/37** allocations and **37/37** residuals agreed with the worked examples. Local sample evaluation reported **24 PASS, 13 REVIEW, 0 FAIL**. The worked samples contain some richer timestamp-level recommendations and follow-up designs.
- There were no plan-processing fallbacks in the final CSV assembly. The 472 deterministic inference fallbacks are a distinct, explicitly recorded provenance status. The rows were generated directly through the solution API.
