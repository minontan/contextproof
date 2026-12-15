# ContextProof scorecard

Generated 2026-12-16T00:09:23+08:00
- **model:** subq-savant-latest
- **corpus:** RFC series (rfc-editor.org)
- **documents:** 12 RFCs: RFC10084, RFC10086, RFC10087, RFC10088, RFC10090, RFC10091, RFC10094, RFC10096, RFC10097, RFC10099, RFC10102, RFC10107
- **estimated_tokens:** ~143521 (4 chars/token estimate, 12 docs)
- **seed:** 20261215
- **kinds:** distant_pair

## Verdict

**Dependency rate 100%** (2/2 probes): the answer was a short value, correct before the swap, AND moved to the new value after it. **Base accuracy 100%.** **Retrieval-only 0** probes answered correctly but ignored the swap.

Swapped-answer classes: old_only 0, new_only 2, both 0, neither 0

## Per probe

| id | kind | base answer | swapped answer | base ok | swap ok | dependent |
|---|---|---|---|---|---|---|
| distant_pair-000 | distant_pair | cobalt-meadow | jade-ridge | yes | yes | yes |
| distant_pair-001 | distant_pair | opal-anchor | ivory-quarry | yes | yes | yes |

Expected before/after each probe: distant_pair-000: `cobalt-meadow` -> `jade-ridge`, distant_pair-001: `opal-anchor` -> `ivory-quarry`

## What this does NOT prove

- A high dependency rate shows the answer moved with one distant fact; it does not show the model read *everything*.
- A low rate is not proof of retrieval: the model may simply have failed the question.
- One sample per probe: no variance is measured, so treat the rate as indicative.
- Token counts are 4-chars-per-token estimates, not the provider's count.
