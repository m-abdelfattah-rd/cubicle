# Review experiment decision rule, DRAFT awaiting owner decision

Status OPEN, not preregistered approval. No experiment today. The observed holdout is exposed and cannot be reused as independent evidence for a changed gate.

## Fixed design proposed

- Same 30 task inputs, same task-bound 3-repo context (full-context exception preserved), same generator/version/temperature.
- Save one baseline per task; review only its paired copy. Judge origin-blind in a seeded random order. Evaluate both outputs against the same source data.
- New sealed holdout defects and independently labeled clean sample, separated from development. Freeze input hashes, prompt/settings, code SHA and rule before generation.
- Report gate pass rate, independent verdict and scores, any critical fabrication, actual attempts including429/retries, tokens and failures. Bootstrap by task (10000 seeded resamples), not by individual score observations.
- Candidate adoption: improvement >=15 percentage points, 95% paired confidence interval entirely above0, no increase in confirmed critical fabrications, and total generation+review cost <=2x baseline generation cost. This rule is a proposal, not an authorized threshold change. Owner must confirm.
- If the interval crosses0, sample is incomplete, judge parsing fails, gold labels are missing, or gate recall remains below target: INCONCLUSIVE, never declare review useful.

## Budget and dependency

30 generation +30 reviews +60 independent judgments =120 base calls if one judgment per output; retries add to the cap and must be reserved separately. Split across days if needed under the daily450 guard. A different batching design must freeze the revised count before starting. No paid calls.

Dependencies: corrector item13 currently below90%, item14 live ten-draft parser run pending. Run only after these are resolved or explicitly report the resulting limitation. Account dates are Los_Angeles quota days, not UTC days. Manual workflow only, not automatically scheduled by this document.
