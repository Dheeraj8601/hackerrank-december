# Reading evidence quality

Analysis.metrics returns categorical quality alongside measured performance. No composite score or arbitrary sample-size cutoff is used. Source references and request identity accompany each metric. Verify the requested success event against the brief before interpreting it.

| State | Meaning |
|---|---|
| unavailable | No delivery evidence for the requested group |
| conflicting | Different snapshots for the same event or metric at the latest publication date |
| incomplete | Primary or matching secondary value cannot be calculated, including pending or mixed windows |
| limited | Full reservation projection or unavailable secondary interval or interval spanning the limit |
| sufficient | Complete descriptive evidence with the secondary interval on one side of the limit |

Sufficient can describe a clear failure. Limited can describe a promising result. Neither implies statistical significance of the primary contrast. Eligibility and meets_limit are separate. Where review counts may include repeats, interpret the Wilson interval only as a conditional diagnostic.

sample_size is the secondary denominator. coverage lists selected primary rows, selected secondary rows and distinct deliveries. A selected row can still have a pending count. freshness_days measures age of the oldest selected report relative to as_of. No undocumented expiration rule is applied. temporal_valid checks publication dates after Phase 1 has filtered future data. The limitations list explains gaps. Pairwise checks separately compare definitions, windows, eligibility and status.

For example case_01 delivery_01 has 25 reviewed installs and 12% uninstalls. Its observed limit check fails but the interval crosses 10%, yielding limited evidence. Delivery_04 has an unknown numerator and incomplete evidence. Across 2,110 assigned deliveries, 629 were sufficient, 1,300 limited and 181 incomplete.
