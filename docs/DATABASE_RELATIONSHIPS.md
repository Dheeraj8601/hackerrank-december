# SQLite relationship map

One table per file, named by removing .sqlite. All eight passed integrity_check. No declared foreign keys. Each PK and each additional UNIQUE constraint has a SQLite autoindex. There are no other indexes. Below, unmarked fields are NOT NULL TEXT, ? means nullable, I means INTEGER and R means REAL. D means ISO date stored as TEXT. Times in video rows are integer offsets.

| File | Rows | Primary key | Remaining columns | Additional unique index |
|---|---:|---|---|---|
| ads.sqlite | 221 | ad_id | campaign_id, ad_copy?, cta?, media_path, ad_source, brand | campaign_id + ad_id |
| case_scopes.sqlite | 1,239 | scope_id | case_id?, country, region?, audience, platform, channel, device?, os?, language?, age_band?, eligible I?, max_spend_usd R? | none |
| delivery_report.sqlite | 2,155 | delivery_id | scope_id, delivery_date D, impressions I, clicks I, interactions I?, video_starts I?, spend_usd R, ad_id | none |
| ad_limits.sqlite | 792 | limit_id | scope_id, ad_id, max_spend_usd R?, remaining_capacity I?, effective_on D, reported_on D, reason | none |
| outcome_reports.sqlite | 4,571 | report_id | delivery_id, event, stage, count I?, reported_on D, settles_on D?, measurement_definition? | delivery_id + event + reported_on |
| secondary_reports.sqlite | 2,193 | report_id | delivery_id, metric, numerator I?, denominator I?, window_days I, reported_on D, settles_on D? | delivery_id + metric + reported_on |
| ab_tests.sqlite | 210 | comparison_id + arm_id + delivery_id | assignment_method, changed_element, held_fixed, reported_on D | none |
| video_segment_metrics.sqlite | 594 | segment_report_id | delivery_id, segment_start_ms I, segment_end_ms I, playbacks_at_start I, playbacks_at_end I, cta_clicks I?, reported_on D | none |

## Logical joins checked at load

- Scored and sample case_id sets are disjoint. Each request references one embedded campaign ID in campaign_briefs. The 30 campaign brands identify clients through campaign ads. No client key exists. Each of 207 campaign and 14 peer ads points to a campaign brief. For peers campaign_id indicates comparison context.
- One request has multiple possible scope_id values. Country, region, channel, audience and other placement dimensions describe a scope. They are unsafe join keys. Eligibility and market caps apply at scope level.
- Each delivery and limit references one scope and one ad. For assigned scopes their campaign must match the request. Scope and ad max_spend_usd constrain different totals. Across samples and scored cases 2,110 deliveries are assigned. All 45 unassigned deliveries are peer context.
- Ad ID is the variant identity. Multiple ads can share files and a single variant may contain a gallery. Blank media_path is valid.
- Each report, arm membership or segment references one delivery. Keep report IDs table-qualified. The 98 comparisons reuse arm labels. Cite comparison/arm/delivery together. Avoid raw many-to-many joins across report tables, which inflate spend.
