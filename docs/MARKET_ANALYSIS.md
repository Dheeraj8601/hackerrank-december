# Comparing markets

Call marketing.analytics.markets.markets(analysis). The markets mapping is keyed by scope_id and contains the original scope evidence plus performance. Each scope preserves country, region, audience, platform, channel, device, language, eligibility and budget cap. Ad-specific limits accompany applicable deliveries. Ineligible and empty scopes remain visible.

The comparison list references the two scope keys in display order. Resolve those keys to recover all metric inputs, references, uncertainty and compliance flags. Pairs must belong to the same request and share success event, secondary metric, measurement definitions, window length and observation or projection status. Both scopes must be eligible with usable evidence. The entire observation period is summarized per scope. Different calendar dates and audience mixes can confound these comparisons.

Compare cost per outcome directly. For confirmed-volume and net-value objectives compare outcomes or net contribution per dollar of applicable spend. Never order markets by absolute counts. The reported difference is second minus first, with relative percent only for a positive baseline. A failed secondary limit remains visible independently from descriptive comparability.

For example case_01 has Seattle scope_29 and Boston scope_110. The pending Seattle observation prevents a complete comparison. The difference is null. Across the 537 requests, 1,194 assigned scopes yielded 157 comparable pairs and 709 withheld pairs. These are descriptive screens, not causal tests.
