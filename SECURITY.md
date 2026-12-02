# Security notes

DelayPenalty holds no funds and has no owner. The risks are about wrong verdicts that another contract might act on.

## Threats and what is left

| Threat | What the contract does | What is left |
|---|---|---|
| The document behind a URL changes between opening the case and the round | URL and SHA-256 are pinned when the case is opened. A mismatch produces a bounded `RETRY` (3 attempts, then `EXHAUSTED`). No verdict is ever computed from unpinned bytes. | A live URL can be unavailable for a while; the case then ends as `EXHAUSTED` and has to be opened again. |
| Prompt injection inside the notice | The notice is shown as numbered, untrusted data; angle brackets are removed so it cannot close its own block; the model answers with four numbers only; clause kind, dates and the penalty come from code. | **A model that obeys the injected text is not detected by code.** In the sample injection scenario a fooled answer would give `FULL_RELIEF` and penalty 0 (`test_what_a_fooled_model_would_cost_in_the_injection_scenario`). If all validators run models that are fooled the same way, they will agree. Resistance has to be measured with live runs; see `LIVE_RECORD.md`. |
| The leader reports facts it did not read | Validators recompute every stored fact (clause kind, event dates, cause sentence text) from the leader's answer on their own copy and reject any difference. | none known |
| The model invents references (a clause that does not exist, a sentence out of range) | A `MATCH` with a bad reference is turned into `UNCLEAR`, which gives `UNDETERMINED`. | none known |
| Doubt turned into a penalty | `UNCLEAR`, an unreadable period, or an untagged clause all give `UNDETERMINED` with penalty 0. Other contracts must check `is_final` before paying. | `UNDETERMINED` can be sticky: the case is not re-assessed, a new case must be opened. |
| A forged or irrelevant notice | Not addressed. The hash proves which bytes were read, not who wrote them or whether the event happened. | The notice must come from a source the parties trust. |
| False deal terms (delivery date, rate, cap, value) | The terms are stored publicly with the proposer's address. | They are **not verified**. Use the result only where both parties agreed on the terms. |
| Unsafe URLs for validators to fetch | Only `https`, DNS names, no credentials, no port, no IP literal, no local-looking suffix, at most 300 characters. | It is a filter. The contract cannot see DNS resolution or redirects. A name that resolves to an internal address returns bytes that still have to match the pinned SHA-256. |
| Spam | At most 5 open cases per proposer; documents at most 32 KB and 200 sentences; every case is assessed once. | Transaction fees are the only other limit. |

## Behaviour worth knowing

* The leader and the validators use the same code path, so a bug in the shared round code affects both in the same way. Direct-mode tests cover the comparison logic with forged leaders; they do not replace live consensus runs.
* Sentence numbers are not compared between validators, only the readings they lead to. Two different but valid sentences are accepted when code reads the same clause and the same dates from them.
* Dates are calendar days with no time zones.

## Not legal advice

The contract applies one formal scheme to fictional sample documents. It does not decide whether a real event is force majeure under any law.
