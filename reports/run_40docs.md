# ContextProof scorecard

Generated 2026-12-15T23:57:13+08:00
- **model:** subq-savant-latest
- **corpus:** RFC series (rfc-editor.org)
- **documents:** 40 RFCs: RFC10040, RFC10041, RFC10042, RFC10049, RFC10050, RFC10051, RFC10052, RFC10053, RFC10054, RFC10055, RFC10056, RFC10057, RFC10063, RFC10064, RFC10065, RFC10066, RFC10067, RFC10068, RFC10069, RFC10070, RFC10073, RFC10075, RFC10076, RFC10078, RFC10079, RFC10080, RFC10082, RFC10083, RFC10084, RFC10086, RFC10087, RFC10088, RFC10090, RFC10091, RFC10094, RFC10096, RFC10097, RFC10099, RFC10102, RFC10107
- **estimated_tokens:** ~764142 (4 chars/token estimate, 40 docs)
- **seed:** 20261215
- **kinds:** distant_pair,contradiction,order_trap

## Verdict

**Dependency rate 100%** (3/3 probes): the answer was a short value, correct before the swap, AND moved to the new value after it. **Base accuracy 100%.** **Retrieval-only 0** probes answered correctly but ignored the swap.

Swapped-answer classes: old_only 0, new_only 3, both 0, neither 0

## Per probe

| id | kind | base answer | swapped answer | base ok | swap ok | dependent |
|---|---|---|---|---|---|---|
| distant_pair-000 | distant_pair | cobalt-meadow | jade-ridge | yes | yes | yes |
| contradiction-000 | contradiction | U2 | Gate X6 | yes | yes | yes |
| order_trap-000 | order_trap | $900,057 | $854,028 | yes | yes | yes |

Expected before/after each probe: distant_pair-000: `cobalt-meadow` -> `jade-ridge`, contradiction-000: `U2` -> `X6`, order_trap-000: `$900,057` -> `$854,028`

## What this does NOT prove

- A high dependency rate shows the answer moved with one distant fact; it does not show the model read *everything*.
- A low rate is not proof of retrieval: the model may simply have failed the question.
- One sample per probe: no variance is measured, so treat the rate as indicative.
- Token counts are 4-chars-per-token estimates, not the provider's count.
