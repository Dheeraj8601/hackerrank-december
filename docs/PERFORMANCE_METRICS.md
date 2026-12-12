# Performance metrics

Construct Analysis(tools, case_id) from marketing.analytics. Call metrics with case delivery IDs. The Phase 1 cutoff applies throughout. Results carry the request source and ID, brief, delivery and report references, scope and ad limits, input values, observed dates, window lengths, measurement definitions, formula, status and missing reason. Dates and Decimal values remain native Python types.

Deduplicate delivery IDs. Select the latest visible stage=outcome snapshot for the exact success_event and latest matching secondary_metric per delivery. Ignore funnel proxies. Reject contradictory latest rows. Withhold incomplete totals, mixed definitions and mixed secondary windows. Counts already reconciled for returns or cancellations remain unchanged. Use the request's event as the machine-readable definition and retain the original brief and question for review. Unstructured exceptions beyond the signed forms below require later interpretation.

| Output | Calculation |
|---|---|
| spend, impressions, clicks | Sum over distinct deliveries |
| ctr_pct, cpc | 100 × clicks / impressions, spend / clicks |
| conversion_pct | 100 × qualifying events / clicks, a descriptive yield without a unique-person assumption |
| max_confirmed_outcomes | Sum qualifying counts, including measured zero |
| cost_per_outcome | Spend / qualifying count, lower is better |
| secondary_pct | 100 × summed numerator / summed denominator. Apply inclusive request operator without rounding |
| returns, cancellations | Numerator when the requested rate explicitly names that event |
| contribution | Qualifying units × signed unit amount |
| incentive_cost | Units × explicit incentive, otherwise unavailable |
| net_value | Contribution less applicable incentive and media spend, higher is better |

Missing and zero denominators yield no rate. Spend and prices use Decimal. Structured outcome_value_usd is treated as retained-unit contribution as in the worked plans. For dated signed question prices, check publication/effect against cutoff and match ad ID. These prices include credits. For signed full reservations in visible limit reasons, require per-order credit and a single matching limit. Project units as floor(reservation price × historical outcomes / historical spend). Deduct the reservation price instead of historical spend. No speculative defaults or duplicate deductions. Negative results are preserved. An ad limit is evidence for later feasibility, not an instruction to allocate.

Examples from the release:

- case_01 delivery_01 spent $72 for 12 qualifying orders, yielding $6 per order. Three uninstalls out of 25 give 12%, above the 10% ceiling.
- case_36's two signed contributions are $22 and $25 per unit.
- case_343 delivery_1075 produces projected net value $57.30. It is conditional on unchanged yield and a full reservation.

For unrelated cohorts, request separate metrics. Use the experiment and market interfaces for guarded comparisons. The engine does not forecast demand or optimize allocations.
