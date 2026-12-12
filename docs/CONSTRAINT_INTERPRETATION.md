# Source-bound constraints

The agent reads the unmodified request. A Reading contains requested tool names and at most four hints, each with a kind, exact quote and mandatory flag. A quote absent from the question rejects that case interpretation. A Rule stores source case ID, original text or structured value, normalized value, units, kind, mandatory flag and verified or unresolved state. See marketing/agent/constraints.py.

- Structured budget, objective, success event, financial terms and inclusive secondary operator come directly from the request. Phase 2 resolves supported signed unit prices and incentives. Null remains unknown.
- Deterministic forms include minimum confirmed outcomes, spend bounds, reserves, cost ceilings, explicit ad inclusion/exclusion, full or single bookings, shared ad caps, test fees and signed bundle limits. Choose the latest shared revision published and effective by as_of.
- Scope and advertisement permissions come from Phase 1. An exact geographic, audience or channel quote can further narrow the matching scopes. An interpretation cannot extend eligibility. Separate live-mode routing checks require a published zero numerator and nonzero denominator.
- A lone alphabetic or hyphenated ad label made of words from the brief or success event is treated as context unless it contains a restriction keyword. This heuristic addresses descriptive fragments misclassified as ad IDs. Mandatory unresolved hints block spending. Advisory hints remain in the trace. Placement approval that needs unverified visual proof is held. Test costs are assessed against the rollout balance.

This is a finite parser. New prose forms, combinations of multiple geography hints, and novel pricing arrangements require review. Multiple mandatory scope filters intersect. A model may omit a restriction or interpret a descriptive phrase as mandatory. Replay exercises only deterministic forms. It is not evidence that the language model understood all requests.
