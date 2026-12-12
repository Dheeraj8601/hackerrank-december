# Release data at 44cc3a7

All names below are relative to dataset/. Published filenames match disk. The performance data are synthetic. Each request stands alone.

## marketing_requests.csv

500 unique scored cases. Types are logical CSV interpretations. Only the two optional money columns contain blanks.

| Field | Type | Observed |
|---|---|---|
| case_id | string | 500 distinct |
| campaign_id | string | 30 campaigns, 30 campaign brands, no separate client identifier |
| question | text | 329 distinct, including booking and pricing rules |
| as_of | ISO date | 2026-01-13 through 2026-12-20 |
| decision_deadline | ISO date | 2026-01-17 through 2026-12-23 |
| budget_usd | money | 18 values from 120 to 215 |
| objective | enum | cost_per_outcome 418, net_value 52, max_confirmed_outcomes 30 |
| success_event | string | 30 distinct |
| outcome_value_usd | nullable money | 464 blank, 18 each at 26 and 42 |
| incentive_cost_usd | nullable money | 490 blank, 0.55 to 3 when present |
| secondary_metric | string | 33 distinct |
| secondary_operator | enum | 490 <= and 10 >= |
| secondary_limit_pct | decimal percent | 16 thresholds from 2 to 95 |

Target case_36 gives $22 and $25 per qualifying unit for ad_09 and ad_11 in prose, already adjusted for returns and credits. A blank value field cannot imply zero. Case_37 asks where to fund first app orders. Samsung case_54 allows one California booking subject to returns. Parse the question even when objectives repeat.

sample_marketing_requests.csv has the same fields and 37 IDs disjoint from scored requests. sample_output.csv matches those IDs and all five JSON columns parse as arrays. In case_01 Starbucks funds ad_12 in scope_110 for $55 and ad_13 in scope_29 for $110, leaving $15. output.csv here is header only. See the [output contract](REQUIREMENTS_MATRIX.md).

## Join map and examples

All eight SQLite quick checks passed. Tables share the file stem. Counts cover the entire archive.

| File | Rows | Grain and example |
|---|---:|---|
| case_scopes.sqlite | 1,239 | case_id to scope_id across 537 cases, 20 countries, 63 regions and 16 channels. scope_01 is ineligible in Seoul. |
| ads.sqlite | 221 | ad_id is the output variant. 207 campaign and 14 peer ads across 10 peer brands. ad_28 contains AT&T plan copy and Shop Now CTA. |
| delivery_report.sqlite | 2,155 | scope_id and ad_id to delivery_id. delivery_01 spent $72 on ad_13 in scope_110 with 6,400 impressions and 168 clicks. |
| ad_limits.sqlite | 792 | scope plus ad, effective and reported dates. ad-limit_01 caps ad_12 in scope_110 at $55 with capacity 12. |
| outcome_reports.sqlite | 4,571 | delivery snapshots, 2,289 funnel and 2,282 outcome rows. outcome-report_01 records 25 installs, an intermediate event. |
| secondary_reports.sqlite | 2,193 | delivery, metric, window and snapshot. secondary-report_01 has 3 uninstalls in 25 over seven days. |
| ab_tests.sqlite | 210 | 98 comparisons with reused arm labels. ab-test_01 arm_01 includes delivery_01. Group by comparison and arm before pooling. |
| video_segment_metrics.sqlite | 594 | video-segment_01 covers delivery_03 at 0–3000 ms with 1,180 starts and 690 remaining. |

Index all 30 campaign_briefs/*.md by internal campaign_id. For example amazon.md maps campaign_18 to first fulfilled grocery orders, $640 total and up to $320 testing. Use the request budget for the decision. Check country, region, audience, platform, channel, device, OS, language and age before funding. Keep 45 scopes without case or eligibility separate. Check peer comparability through catalog and delivery context.

## Coverage and uncertainty

Direct scored joins reach all 500 cases and 1,584 deliveries (2025-02-18 through 2026-12-09), none after case cutoff or mismatched by campaign. All have some outcome-table evidence, potentially funnel only. 1,542 have secondary rows. 54 outcome-table and 11 secondary rows postdate cutoff. Comparisons reach 206 deliveries in 96 cases and segment data 48 in 26. Avoid multiplying spend by joining raw snapshots together.

Archive-wide SQL NULL counts include 62 outcome counts, 77 secondary numerators, 4,049 missing measurement definitions and 4,509 outcome and 2,116 secondary settlement dates absent. Also missing are 593 scope caps, two languages, 774 capacities, 1,252 video starts, three copy fields and 18 CTAs. Check applicability before treating gaps as defects.

## Media

All 60 JPEG files have JPEG start and end markers and 28 MP4 files have ftyp headers. Split media_path on line breaks relative to dataset/. Three distinct multiline strings encode DailyObjects and Chagee galleries reused across variants such as ad_33 and ad_36. Empty paths occur. This inventory checks file structure and links only. Visual claims require later content inspection.
