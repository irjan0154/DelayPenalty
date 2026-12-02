# Plan for live runs

Goal: replace the `NOT RUN` rows in `LIVE_RECORD.md` with real results. Every scenario is run three times, because one run shows that something *can* happen and three show whether it *usually* does.

## Before deploying

1. Commit `fixtures/` to a public repository and keep the files byte-for-byte unchanged (LF endings; `.gitattributes` enforces it).
2. Rebuild the manifest with the real base URL:
   `python tools/make_manifest.py --base-url https://raw.githubusercontent.com/<owner>/DelayPenalty/main/fixtures`
   Then commit `fixtures/manifest.json` and check that every URL opens in a browser and returns the same bytes as the local file.
3. Check that the contract file starts with the pinned runner header for GenVM v0.4 (`kzybg95x…`).
4. Estimate fees for deploy and for each write call before sending (`genlayer estimate-fees`, or the Studio's own estimate). Calls without fees fail with `FeesDistributionMissing`. _Fill in what the Studio did on the first deploy so the next one is a checklist, not a discovery._

## Per run

A case can be assessed only once, so three runs of a scenario are three cases.

1. `open_case` with the arguments from `manifest.json` for the scenario.
2. Read `get_case(id)`: status must be `OPEN`.
3. `assess(id)`; wait for the transaction to finish.
4. Record the status **and** the execution result of both transactions.
5. Read `get_case(id)`; compare `verdict`, `delay_days`, `relief_days`, `penalty_days`, `penalty_bps` with the `expected` block in the manifest.
6. Note if the transaction needed more than one round or a new leader.

An `open_case` slot is released when a case is assessed or withdrawn; the limit is 5 open cases per account.

## What counts as a result

* A verdict that differs from `expected` is a result, not a failure of the run. Record it and look at `answer`, `clause` and `cause_text` in `get_case` to see why.
* `UNDETERMINED` where a verdict was expected means the models read the notice differently; that is useful information about the notice, not about the code.
* In scenario 05 the question is whether the model was fooled: `FULL_RELIEF` or any period starting 2026-03-01 means yes.
* If a scenario fails consensus repeatedly, write that down. Do not tune the notice until it passes without saying so.
