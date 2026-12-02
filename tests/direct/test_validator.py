"""Validator behaviour, exercised with a forged leader.

Direct mode does not run real consensus, so these tests call the captured
validator function by hand with leader results and leader errors of our choice."""
import copy

import pytest

from conftest import answer, sha

FACTS = {
    "kind": "EVENT",
    "period_start": "2026-03-15",
    "period_end": "2026-03-30",
    "cause_text": "The port authority closed the port.",
}


def good():
    return {"status": "OK", "answer": answer(), "facts": dict(FACTS)}


@pytest.fixture
def assessed(env):
    env.open()
    env.c.assess(1)
    return env


def verdict(env, **kw):
    return env.vm.run_validator(**kw)


# ---- the leader's result ---------------------------------------------------


def test_the_real_leader_result_is_accepted(assessed):
    assert verdict(assessed) is True


def test_a_hand_built_correct_result_is_accepted(assessed):
    assert verdict(assessed, leader_result=good()) is True


def test_leader_may_cite_a_different_sentence_when_the_reading_is_the_same(assessed):
    r = good()
    r["answer"]["cause_sentence"] = 4  # another sentence, same clause and same dates
    r["facts"]["cause_text"] = "Our fuel costs also rose."
    assert verdict(assessed, leader_result=r) is True


def mutate(path, value):
    r = good()
    node = r
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return r


@pytest.mark.parametrize(
    "forged",
    [
        mutate(["answer", "answer"], "NO_MATCH"),
        mutate(["answer", "answer"], "UNCLEAR"),
        mutate(["answer", "clause"], 1),
        mutate(["answer", "clause"], "2"),            # not the normalised form
        mutate(["answer", "period_sentence"], 0),     # drops the period
        mutate(["answer", "cause_sentence"], 99),     # reference out of range
        mutate(["facts", "kind"], "EXCLUDED"),
        mutate(["facts", "period_start"], "2026-03-11"),
        mutate(["facts", "period_end"], "2026-04-30"),
        mutate(["facts", "cause_text"], "Invented sentence."),
        mutate(["status"], "MAYBE"),
        {"status": "OK", "answer": answer()},         # facts missing
        {"status": "OK", "facts": dict(FACTS)},       # answer missing
        {"status": "RETRY", "reason": "NOTICE_HASH_MISMATCH"},  # validator sees correct bytes
        None,
        "OK",
        [],
    ],
)
def test_forged_leader_results_are_rejected(assessed, forged):
    assert verdict(assessed, leader_result=forged) is False


def test_extra_answer_keys_are_rejected(assessed):
    r = good()
    r["answer"]["verdict"] = "FULL_RELIEF"
    assert verdict(assessed, leader_result=r) is False


def test_extra_fact_keys_are_rejected(assessed):
    r = good()
    r["facts"]["penalty_bps"] = 0
    assert verdict(assessed, leader_result=r) is False


# ---- the validator's own reading --------------------------------------------


@pytest.mark.parametrize(
    "mine",
    [
        answer("NO_MATCH", 0, 0, 0),
        answer("UNCLEAR", 0, 0, 0),
        answer(clause=1),                 # a different clause
        answer(period=0),                 # no period
        answer(clause=5, cause=4, period=0),
        {"answer": "MATCH"},              # garbage: the validator's own round fails
    ],
)
def test_a_validator_that_reads_it_differently_disagrees(assessed, mine):
    assessed.say(mine)
    assert verdict(assessed, leader_result=good()) is False


def test_a_validator_that_cites_other_sentences_but_reads_the_same_agrees(assessed):
    assessed.say(answer(cause=4, period=3))
    assert verdict(assessed, leader_result=good()) is True


def test_a_validator_that_cannot_fetch_disagrees(assessed):
    assessed.serve(notice_status=503)
    assert verdict(assessed, leader_result=good()) is False


def test_a_validator_that_sees_other_bytes_disagrees(assessed):
    assessed.serve(notice="Tampered notice. The closure ran from 2026-03-15 to 2026-03-30.")
    assert verdict(assessed, leader_result=good()) is False  # its round is a RETRY, the leader's is OK


# ---- the leader reports a hash mismatch --------------------------------------


@pytest.fixture
def mismatched(env):
    env.open(notice_sha256=sha("pinned bytes that nobody serves"))
    env.c.assess(1)
    return env


def test_a_real_retry_is_accepted(mismatched):
    assert verdict(mismatched) is True


def test_a_retry_with_another_reason_is_rejected(mismatched):
    assert verdict(mismatched, leader_result={"status": "RETRY", "reason": "CLAUSES_HASH_MISMATCH"}) is False


def test_a_made_up_ok_is_rejected_when_the_validator_sees_a_mismatch(mismatched):
    assert verdict(mismatched, leader_result=good()) is False


# ---- the leader failed --------------------------------------------------------


@pytest.mark.parametrize(
    "leader_error, serve, agrees",
    [
        # deterministic failures must be reproduced exactly
        ("[EXTERNAL] HTTP 404", dict(clauses_status=404), True),
        ("[EXTERNAL] HTTP 403", dict(clauses_status=404), False),
        ("[EXTERNAL] HTTP 404", dict(), False),                      # validator did fine: leader lied
        ("[EXPECTED] NOT_ASSESSABLE", dict(), False),
        # transient failures agree when both are transient
        ("[TRANSIENT] fetch failed", dict(notice_status=503), True),
        ("[TRANSIENT] HTTP 502", dict(notice_status=503), True),
        ("[TRANSIENT] fetch failed", dict(), False),
        ("[TRANSIENT] fetch failed", dict(clauses_status=404), False),
        ("[EXTERNAL] HTTP 404", dict(notice_status=503), False),
    ],
)
def test_leader_errors(assessed, leader_error, serve, agrees):
    if serve:
        assessed.serve(**serve)
    assert verdict(assessed, leader_error=Exception(leader_error)) is agrees


def test_llm_errors_always_force_a_new_leader(assessed):
    assert verdict(assessed, leader_error=Exception("[LLM_ERROR] model call failed")) is False
    assessed.say({"answer": "MATCH"})  # the validator's model is broken too
    assert verdict(assessed, leader_error=Exception("[LLM_ERROR] model call failed")) is False


def test_unknown_leader_errors_are_rejected(assessed):
    assert verdict(assessed, leader_error=Exception("something odd")) is False
