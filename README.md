# DelayPenalty

An intelligent contract for GenLayer (GenVM v0.4) that settles one narrow dispute between two businesses:

> A supplier delivered late and the supply agreement charges a penalty per day of delay. The supplier sends an official notice (a port authority order, a chamber of commerce letter) and claims force majeure. The buyer says the real reason was commercial. **Which days of the delay, if any, are excused?**

The contract returns a verdict and a penalty in basis points that another contract (an escrow, for example) can read and pay out on.

> Fictional sample data only. This is a technical demonstration of one formal scheme ("the cause named in the notice falls under a listed clause"), not legal advice. Whether a real event is force majeure depends on facts and law that this contract does not and cannot judge.

## Why this needs GenLayer

Without GenLayer, somebody has to read the notice and decide whether its cause falls under the contract's list of excusing events. That somebody is one of the two parties, or a server run by one party, or an oracle with a single model. The dispute is exactly about that reading.

With GenLayer, several validators fetch the same pinned documents, read them independently with their own models, and the transaction is accepted only if they agree on the decisive fields. The result is a state change other contracts can trust and an appeal path if the first reading was wrong.

## How it works

1. `open_case` records two document references (URL + SHA-256) and the deal terms: due date, delivery date, daily rate, cap, order value.
   - the **clauses document** lists the events that excuse a delay. Lines look like `2. [EVENT] Closure of a port by a public authority.` or `5. [EXCLUDED] Increase in fuel prices.`
   - the **notice document** is the supplier's notice.
2. `assess` runs one consensus round. Every validator:
   - downloads both documents and checks the SHA-256 (a mismatch is a bounded retry, never a verdict);
   - numbers the clauses and the notice sentences **in code**;
   - asks its model one closed question and gets back four numbers (no free text);
   - lets code do the rest.
3. Code computes the verdict and the penalty from integers.

### What code decides and what the model decides

| Code (deterministic) | Model (non-deterministic) |
|---|---|
| fetching, hash check, size limits | which numbered clause the cause in the notice falls under (or none, or unclear) |
| numbering of clauses and sentences | which numbered sentence states the cause |
| clause kind (`EVENT` / `EXCLUDED`) from the tag in the clauses file | which numbered sentence states the first and last date of the event |
| reading the two ISO dates out of that sentence | |
| late days, overlap with the event period, penalty in bps, cap | |
| verdict | |

The model never writes text that ends up in state and never sees the penalty.

### Penalty arithmetic

* Late days are calendar days `due + 1 .. delivered`, inclusive. The due day itself is on time.
* Relieved days are the late days that fall inside the event period (`start .. end`, inclusive) of a qualifying clause.
* `penalty_bps = min((late days - relieved days) * rate_bps, cap_bps)`. Example: 50 bps per day, cap 2000 bps.
* `penalty_amount = order_value * penalty_bps // 10000` (integer division).

### Verdicts

| Verdict | Meaning |
|---|---|
| `NO_DELAY` | delivered on or before the due date; no documents are read |
| `FULL_RELIEF` | a qualifying event covers every late day; penalty 0 |
| `PARTIAL_RELIEF` | a qualifying event covers some late days |
| `FULL_PENALTY` | no relief: the cause is in an excluded clause, matches no clause, or the event period does not touch the delay |
| `UNDETERMINED` | the notice or the clauses do not decide clearly; **no penalty is assigned** (doubt is never turned into a penalty) |

`NO_MATCH` (the notice clearly names a cause that is in no clause) is a finding, so the penalty applies: under the sample terms relief has to be shown. `UNCLEAR` is doubt, so the verdict is `UNDETERMINED`.

## Consensus: what the validators compare

Each validator reruns the whole round on its own copy of the documents. A round result is accepted only if:

* `answer` (`MATCH` / `NO_MATCH` / `UNCLEAR`) and `clause` are equal;
* the event period (start and end dates, as read by code) is equal;
* every stored fact the leader sent (clause kind, dates, the cause sentence text) equals what the validator derived from the leader's answer on its own copy;
* the leader's answer is exactly in normalised form (no extra keys, no string numbers).

Sentence numbers are checked (in range, readable) but not compared: two sentences can state the same period.

Failure paths use the four error classes: `[EXPECTED]` and `[EXTERNAL]` must match exactly, `[TRANSIENT]` agrees when both sides are transient, `[LLM_ERROR]` always disagrees so the transaction gets a new leader.

## Interface

| Method | Kind | Purpose |
|---|---|---|
| `open_case(clauses_url, clauses_sha256, notice_url, notice_sha256, due_date, delivered_date, rate_bps, cap_bps, order_value)` | write | returns the case id |
| `assess(case_id)` | write | one consensus round |
| `withdraw(case_id)` | write | proposer only, before assessment |
| `get_case(case_id)`, `get_verdict(case_id)`, `get_stats()` | view | inspection |
| `is_final(case_id)`, `penalty_bps(case_id)`, `penalty_amount(case_id)` | view | for other contracts; they revert with `[EXPECTED] NOT_FINAL` unless the verdict is final |
| `open_slots(proposer)` | view | remaining open-case slots (limit 5 per proposer) |

Dates are `YYYY-MM-DD`. Documents must be UTF-8, at most 32 KB and 200 sentences.

## Repository

```
contracts/delay_penalty.py   the contract (one file, pure logic first, class last)
fixtures/                    fictional agreement, six notices, scenarios.json, manifest.json
tools/make_manifest.py       SHA-256 manifest + ready open_case arguments
tools/mutate.py              small mutation test for the pure logic
tests/direct/                direct-mode tests
docs/                        live-run plan, mutation notes
LIVE_RECORD.md               what was actually run on a network (and what was not)
SECURITY.md                  threats and what is left
```

## Running the tests

```
pip install -r requirements.txt
pytest
```

203 tests: pure logic, contract flow, forged-leader validator tests, and the six fixture scenarios. They run in GenLayer's direct mode with a mocked web and a mocked model.

**What this does not prove.** Direct mode does not run real multi-validator consensus and never calls a real model. Whether different models agree on the sample notices, and whether they resist the injected instructions in scenario 05, can only be shown by live runs. See `LIVE_RECORD.md` for the current state.

## Limitations

* Deal terms (dates, rate, cap, value) are declared by whoever opens the case; the contract does not verify them.
* The contract proves which bytes were read (SHA-256), not that the notice is genuine or that the event happened.
* The event period must be stated in one sentence with exactly two ISO dates, start before end. A one-day event, or dates in another format, gives `UNDETERMINED`.
* Only the formal scheme described above; no foreseeability, mitigation or causation analysis.
* The contract holds no funds. `penalty_amount` is a figure for other contracts to use.
