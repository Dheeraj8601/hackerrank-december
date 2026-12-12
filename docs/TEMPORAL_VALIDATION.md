# Cutoff and availability

Dates have calendar-day precision. There are no publication clock times, timezones or separate conversion timestamps. Use datetime.date and inclusive comparisons. Do not infer an intraday order.

1. Request as_of caps historical evidence. An earlier ISO date or date object can narrow retrieval. Later cutoffs are rejected even before decision_deadline. The deadline concerns action timing only.
2. delivery_date is the observation date. No publication column exists for delivery rows. Use it as the earliest observable day, an explicit assumption. Briefs, scope eligibility and catalog metadata have no validity history and are treated as static. Case creative lookup uses visible links.
3. Require both effective_on and reported_on by cutoff for limits. Return visible history without silently selecting a superseding cap.
4. For outcomes, secondary metrics, arm memberships and video segments require delivery_date <= reported_on <= cutoff. Missing required dates fail ingestion. The visible predicate also excludes absent dates. Reject publication before delivery or settlement before publication. No such conflicts were observed.
5. A future settles_on on a visible pending row is a schedule only. Never promote null to a result when that day passes. A populated count may have no settlement timestamp. Missing settlement alone does not imply pending. Preserve zero separately. Check stage, event, denominator, measurement definition and window before drawing conclusions.

Tools return all visible snapshots, including funnel stages. Never sum revisions. Later metric logic must choose compatible snapshots and assess window completeness. An arm visible alone does not establish a completed result.

## Regression evidence

Scored joins exclude 54 outcome-table and 11 secondary rows published after cutoff. Of 1,584 direct deliveries, 42 have no linked secondary report. In sample case_01 secondary-report_04 is published June 5 with a null numerator and scheduled settlement June 8, beyond the June 7 decision deadline. Tests verify earlier exclusion and cutoff visibility. Synthetic date checks cover missing dates, conflicts and late reports. Independent set comparisons check retrieved IDs against raw publication dates.
