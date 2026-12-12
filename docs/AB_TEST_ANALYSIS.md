# Experiment interpretation

Call marketing.experiments.analyze(analysis, comparison_id) on a case Analysis. It rejects missing or unpublished comparisons. Group only that comparison's visible rows by arm. Keep original assignment, changed element, fixed factors and composite evidence keys. Each arm includes delivery-level results, ads, exposure, spend, counts, review denominator, windows and pooled performance where permitted.

Use explicit control or treatment language in assignment_method. Otherwise preserve unknown and display by arm ID. Compare the second displayed arm minus the first. Relative change is 100 × difference / first only for positive baselines. Secondary changes use percentage points. A multi-delivery arm requires documented disjoint subjects or a passed roster deduplication. Unresolved refill overlap, incompatible definitions or windows, missing outcomes and incomplete pairs block pooled contrasts. Absolute volume and value require equal spend for a raw contrast. Unequal secondary denominators are flagged.

The funding-support flag means the observed experiment can inform review. It requires an interpretable pair, known direction, comparable placement, eligible scopes, distinct single variants, compatible outcomes and at least one observed secondary pass. It does not certify superiority or authorize rollout. Review assignment, offer, creative differences and uncertainty before attribution. Exposures and reviewed denominators are not automatically randomized subject counts.

For case_01 and ab-test_01 the two costs were $6 and $9. The second minus first difference is $3 (+50%). The secondary rates were 12% and 4% (−8 points). Their 95% Wilson intervals are approximately 4.17–29.96% and 0.71–19.54%. Both span the 10% ceiling.

Across samples and scored requests, 98 comparisons yielded 79 descriptive contrasts. 47 met the funding-review screen. No significance claim follows.

## Uncertainty

Use Wilson score intervals on observed secondary counts under an independent binary-trial assumption. No Gaussian approximation to small raw counts. Without subject independence or primary variance data, primary_ci95 stays null. For independently justified Poisson counts at fixed positive spend, independent_poisson=True additionally conditions on the combined count, computes a Wilson interval for the second count's share and transforms each endpoint p by p/(1−p) × spend_first/spend_second. This estimates a yield ratio interval, with an open upper bound for zero first count. It is off by default. Aggregate monetary totals alone cannot establish variance in individual contributions.
