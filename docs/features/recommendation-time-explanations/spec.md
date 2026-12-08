# Truthful recommendation time explanations

Refreshed 2026-12-08 against main `1b79ff1` on
`codex/recommendation-time-explanations`. Commit/PR authorized 2026-12-08;
not integrated, deployed or manually validated. No merge or deployment authorized.
Integrated cost controls and Source Dispatch
are preserved, including the 240-second timeout and disabled background defaults.

## Objective

Explain the selected Content Item's resolved duration honestly without changing
the recommendation decision. Duration is a soft scoring signal: an item longer
than the available window remains eligible and can win.

## Behavior

Every new reason includes `Estimated duration: X minutes; available: Y minutes.`
using the Candidate Action's resolved estimate and the request's available time.
Baseline reasons say `fits your Y-minute window` only when X <= Y, including
equality. When X > Y they say `exceeds your Y-minute window`.
Keep the existing `Recent item`/`Content item` recency distinction and lexical
Goal attribution. Shadow and semantic fallback serve the corrected baseline
reason. Successful semantic ranking retains its existing similarity wording and
both time values, including when there is no matching Goal.

Examples for newly selected recent items:

- Below window: `Recent item that fits your 10-minute window. Estimated duration: 5 minutes; available: 10 minutes.`
- Equality: `Recent item that matches your goal "Bayesian statistics" and fits your 10-minute window. Estimated duration: 10 minutes; available: 10 minutes.`
- Slightly over: `Recent item that exceeds your 10-minute window. Estimated duration: 11 minutes; available: 10 minutes.`
- Substantially over: `Recent item that matches your goal "Bayesian statistics" and exceeds your 10-minute window. Estimated duration: 40 minutes; available: 10 minutes.`
- Unknown duration, one minute available: `Recent item that exceeds your 1-minute window. Estimated duration: 5 minutes; available: 1 minutes.`
- Semantic: `Recent item selected using similarity to your goal "Bayesian statistics". Estimated duration: 40 minutes; available: 10 minutes.`

The fixed `minutes` unit matches the existing semantic wording, including 1.
Known duration takes precedence over summary length, without clamping. Unknown
duration retains the 225 words/minute estimate with a five-minute minimum; it
is an estimate, not a newly inferred or persisted known duration.

## Boundaries

Only explanation generation changes. Preserve scores/weights, relevance/Goal
attribution, candidate eligibility and bounds, suppression/fallback, tie-breaking,
and ranking-mode behavior. The reason supplied for the single new Recommendation
Event equals the response reason. No historical events are rewritten, including
legacy `read_content_item` events. New events retain `consume_content_item`.
The API response schema and UI remain unchanged.

No migration, new dependency, architecture change, provider call, ingestion,
embedding refresh, duration-model or ranking change is required; no ADR is needed.
The refreshed patch also updates the recommendation API example and documents
the fits/exceeds rule in `docs/api-contracts.md`.
