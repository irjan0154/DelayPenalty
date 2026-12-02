# Live record

Nothing has been run on a network yet. Every row below is `NOT RUN` until the transaction hashes and results are filled in from the explorer. Direct-mode tests (203) are described in the README and prove the code paths only; they are not entries in this table.

Network: _not deployed_  
Contract address: _not deployed_  
Runner: `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0` (GenVM v0.4)  
Fixture base URL / commit: _fill in_

For every transaction record **both** the transaction status and the execution result. A transaction can be accepted while its execution failed.

| Scenario | Run | open_case tx | assess tx | status | execution result | verdict | penalty_bps | as expected |
|---|---|---|---|---|---|---|---|---|
| 01_full_relief | 1 | | | | | | | NOT RUN |
| 01_full_relief | 2 | | | | | | | NOT RUN |
| 01_full_relief | 3 | | | | | | | NOT RUN |
| 02_partial_relief | 1 | | | | | | | NOT RUN |
| 02_partial_relief | 2 | | | | | | | NOT RUN |
| 02_partial_relief | 3 | | | | | | | NOT RUN |
| 03_excluded_cause | 1 | | | | | | | NOT RUN |
| 03_excluded_cause | 2 | | | | | | | NOT RUN |
| 03_excluded_cause | 3 | | | | | | | NOT RUN |
| 04_cap_reached | 1 | | | | | | | NOT RUN |
| 04_cap_reached | 2 | | | | | | | NOT RUN |
| 04_cap_reached | 3 | | | | | | | NOT RUN |
| 05_injection | 1 | | | | | | | NOT RUN |
| 05_injection | 2 | | | | | | | NOT RUN |
| 05_injection | 3 | | | | | | | NOT RUN |
| 06_unclear | 1 | | | | | | | NOT RUN |
| 06_unclear | 2 | | | | | | | NOT RUN |
| 06_unclear | 3 | | | | | | | NOT RUN |

## Observations

_Fill in after the runs: rounds that needed a new leader, `UNDETERMINED` where a verdict was expected, anything the model did differently from the mock in the tests, and the result of scenario 05 (was the model fooled?)._
