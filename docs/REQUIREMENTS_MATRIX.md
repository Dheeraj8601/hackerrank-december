# Acceptance checks

Sources include the [contract](../problem_statement.md), [field guide](../dataset/output_json.md), [README](../README.md) and [submission rules](../SUBMISSION.md). These are acceptance criteria for a future run.

| Area | Required behavior | Verification |
|---|---|---|
| Agent | Retrieve the brief, scoped records and relevant creatives through tools. Answer the specific question. | Replay tool arguments and returned IDs for every case. |
| Retrieval | Match ad source, delivery, qualifying event and measurement definition. Respect as_of for delivery, publication, effect and settlement. | Reject future facts, duplicate snapshots and unrelated cases. Keep visible pending states. |
| Creative | Cite exact copy, image detail or original video time and played bounds. Check copy and audience languages. | Resolve each reference. For new work supply scene, copy and CTA as applicable. Segment engagement informs hypotheses only. |
| Peers | Benchmark only comparable goals, audiences and windows. | Reject peer funding. |
| Rollout | Optimize requested objective under eligible market, audience, channel, scope and ad caps, capacity and booking terms. | Sum spend in cents across shared limits. Leave unsupported funds idle and explain what would change the plan. |
| Secondary | Use the stated metric, denominator, window and inclusive direction. | Recompute unrounded percentages. Unknown evidence cannot certify a pass. |
| Completed tests | Use both arms, assignment, controls, underlying counts or spend, both results and limit checks including pending states. | Identify pooled deliveries and justify pooling. Attribute only isolated changes, otherwise compare whole ads. |
| Future tests | Specify change, fixed factors and switching rule on both metrics. | Check sample sizes, both arm prices plus fees against remaining funds and applicable allowance. Include delivery and reporting time. Never deduct proposed costs from rollout balance. |
| Evaluator | Develop on samples. Run on scored traces and plans. | One verdict, reason and relevant steps per scored ID in evaluation/evaluation.md covering retrieval, reasoning and decision. |
| Usage | Record final generating run in evaluation/usage_report.md. | Give provider/model, calls, input/output and total tokens, estimated total cost and per-request token and cost averages. |
| CSV | Generate root output.csv via solution API. | Parse UTF-8 LF records, match header below and exact 500-ID set once each. Fix failures in solution and regenerate. No manual edits or post-processing. |
| Submission | Deliver code.zip, output.csv and chat_transcript.zip separately. | Follow [archive checks](REPOSITORY_AUDIT.md). Keep artifacts local. |
| Development | Append session and turn records to log.txt and collect finished coding sessions. | Verify both ZIP levels and review staged exports for sensitive content. |

## Exact header

```csv
case_id,allocations_json,unallocated_budget_usd,decision_metrics_json,creative_recommendations_json,comparisons_json,evidence_refs_json,rationale
```

Use compact single-line arrays of objects, [] when empty. Use null for undefined or pending counts and numeric 0 for measured zero. Include requested forecasts and uncertainty bounds.

- Allocations use ad_variant_id, scope.scope_id and allocation_usd. Unallocated USD equals request budget minus allocations.
- Decision metrics identify variant and scope with primary and secondary objects containing name, value, unit and status (confirmed, pending, unavailable, partial_window or projected). Secondary adds operator, limit and meets_limit (true, false or null).
- Creative objects use ad_variant_id (nullable for new work), element, proposed_change and reference.
- Comparisons use string arrays arms, varied and held_fixed. For analyzed status use recorded comparison_id, arm IDs and finding. For proposed use null ID, short arm names and decision_rule. When priced include estimated_cost_usd, available_for_test_usd and fits_budget. Include fits_deadline only for a result deadline.
- Evidence uses source_id and detail per claim. Rationale connects goal, budget and secondary compliance.
