# Mutation test of the pure logic

`tools/mutate.py` changes one operator or number on one line of the pure logic in `contracts/delay_penalty.py` (dates, numbering, arithmetic, verdict, validator comparison, and the glue that rebuilds a verdict from a stored result) and runs the tests. A mutant that the tests do not detect "survives" and points at behaviour nobody pinned.

Scope: the pure-logic part only. The contract class, error handling and storage are covered by the flow and validator tests but are not mutated.

## Results

| Run | Mutants | Killed | Survived |
|---|---|---|---|
| First | 256 | 228 | 28 |
| After adding boundary tests | 28 (the survivors) | 23 | 5 |

Total: 251 of 256 detected. The 5 that remain are equivalent mutants, listed below.

## What the first run found

23 of the 28 survivors were real gaps, all at boundaries:

* month lengths (a 30th of February in a leap year, a 32nd of January);
* the highest clause number (99), and the exact limits of `rate_bps` and `cap_bps` (1 and 10000);
* the lowest and highest valid sentence references in a model answer, and a period stated in the first sentence;
* the zeros that `UNDETERMINED` and `NO_DELAY` report for relieved and penalty days;
* two helper paths that were only exercised through the contract (`derived_from_result` and the guard in `results_agree`).

Each is now a named test in `tests/direct/test_pure.py` ("boundaries pinned after the first mutation run").

## Equivalent mutants (cannot change any result)

| Line | Change | Why nothing changes |
|---|---|---|
| `delay_days`: `delivered > due` | `>=` | when they are equal the result is `delivered - due = 0` either way |
| `overlap_days`: `a_start > b_start` | `>=` | when equal both branches pick the same value |
| `overlap_days`: `a_end < b_end` | `<=` | same |
| `relief_days`: `delivered <= due` | `<` | when equal the late window is empty and `overlap_days` returns 0 anyway |
| `penalty_bps_for`: `raw < cap_bps` | `<=` | when equal `raw` and `cap_bps` are the same number |

## Reproducing

```
python tools/mutate.py --workers 2 --out mutation_report.json
python tools/mutate.py --workers 2 --only mutation_report.json --out second.json   # rerun survivors only
```

The first run takes about 7 minutes on two workers.
