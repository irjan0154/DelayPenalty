import pytest

from _loader import load

dp = load()

D = dp.parse_iso_date


# ---- dates ----------------------------------------------------------------


def test_epoch_and_known_days():
    assert D("2000-01-01") == 10957
    assert D("2026-03-10") - D("2026-03-09") == 1


@pytest.mark.parametrize(
    "text",
    [
        "2026-02-29",   # not a leap year
        "2026-13-01",
        "2026-00-10",
        "2026-04-31",
        "2026-1-01",
        "2026-01-1",
        " 2026-01-01",
        "2026-01-01 ",
        "1999-12-31",   # outside the accepted year range
        "2101-01-01",
        "２０２６-01-01",  # non-ASCII digits
        "",
        None,
        20260101,
    ],
)
def test_bad_dates_are_rejected(text):
    assert dp.parse_iso_date(text) is None


def test_leap_day_is_accepted_only_in_leap_years():
    assert D("2028-02-29") is not None
    assert D("2100-02-29") is None  # 2100 is not a leap year


def test_every_day_roundtrips_and_is_consecutive():
    start = dp.civil_to_days(2000, 1, 1)
    end = dp.civil_to_days(2100, 12, 31)
    prev = None
    for n in range(start, end + 1):
        iso = dp.days_to_iso(n)
        assert D(iso) == n
        if prev is not None:
            assert n - prev == 1
        prev = n


# ---- numbering ------------------------------------------------------------


def test_sentences_are_split_in_order():
    text = "First one. Second one!\n\nThird one? Yes."
    assert dp.number_sentences(text) == ["First one.", "Second one!", "Third one?", "Yes."]


def test_decimals_and_dates_do_not_split_sentences():
    text = "The rate is 0.5% per day until 2026-03-09. Next."
    assert dp.number_sentences(text) == ["The rate is 0.5% per day until 2026-03-09.", "Next."]


def test_empty_document_has_no_sentences():
    assert dp.number_sentences("\n  \n") == []


def test_sentence_limit():
    ok = "\n".join("S%d." % i for i in range(dp.MAX_SENTENCES))
    assert len(dp.number_sentences(ok)) == dp.MAX_SENTENCES
    with pytest.raises(ValueError, match="TOO_MANY_SENTENCES"):
        dp.number_sentences(ok + "\nOne more.")


CLAUSES = (
    "Preamble line that is not a clause.\n"
    "1. [EVENT] Natural disaster.\n"
    "2. [EVENT] Closure of a port by a public authority.\n"
    "3. Untagged numbered line is ignored.\n"
    "5. [EXCLUDED] Increase in fuel prices.\n"
    "6. [EXCLUDED] Shortage of drivers.\n"
)


def test_clauses_are_parsed_and_untagged_lines_ignored():
    c = dp.parse_clauses(CLAUSES)
    assert sorted(c) == [1, 2, 5, 6]
    assert c[2] == ("EVENT", "Closure of a port by a public authority.")
    assert c[5][0] == "EXCLUDED"


def test_duplicate_clause_number_is_rejected():
    with pytest.raises(ValueError, match="DUPLICATE_CLAUSE"):
        dp.parse_clauses("1. [EVENT] A.\n1. [EXCLUDED] B.")


def test_no_tagged_clause_is_rejected():
    with pytest.raises(ValueError, match="NO_CLAUSES"):
        dp.parse_clauses("1. Not tagged.\n2. [event] wrong case.")


def test_clause_number_zero_is_ignored():
    with pytest.raises(ValueError, match="NO_CLAUSES"):
        dp.parse_clauses("0. [EVENT] Zero.")


@pytest.mark.parametrize(
    "sentence, expected",
    [
        ("The closure ran from 2026-03-05 to 2026-03-15.", ("2026-03-05", "2026-03-15")),
        ("From 2026-03-05, until 2026-03-15.", ("2026-03-05", "2026-03-15")),
        ("Only one date 2026-03-05 here.", None),
        ("Three: 2026-03-05, 2026-03-07, 2026-03-09.", None),
        ("Reversed 2026-03-15 to 2026-03-05.", None),
        ("Same day 2026-03-05 to 2026-03-05.", None),
        ("Impossible 2026-02-30 to 2026-03-05.", None),
        ("Glued x2026-03-05 to 2026-03-15.", None),
        ("Glued 2026-03-051 to 2026-03-15.", None),
        ("No dates at all.", None),
    ],
)
def test_period_from_sentence(sentence, expected):
    got = dp.period_from_sentence(sentence)
    if expected is None:
        assert got is None
    else:
        assert got == (D(expected[0]), D(expected[1]))


# ---- arithmetic -----------------------------------------------------------

DUE = D("2026-03-10")
DELIVERED = D("2026-03-20")  # late days: 03-11 .. 03-20 = 10 days


def test_delay_days():
    assert dp.delay_days(DUE, DELIVERED) == 10
    assert dp.delay_days(DUE, DUE) == 0
    assert dp.delay_days(DUE, DUE - 5) == 0
    assert dp.delay_days(DUE, DUE + 1) == 1


@pytest.mark.parametrize(
    "start, end, expected",
    [
        ("2026-03-05", "2026-03-25", 10),  # covers everything
        ("2026-03-15", "2026-03-30", 6),   # 15..20
        ("2026-03-01", "2026-03-10", 0),   # ends on the due day: no late day covered
        ("2026-03-01", "2026-03-11", 1),   # touches the first late day
        ("2026-03-20", "2026-03-25", 1),   # touches the delivery day
        ("2026-03-21", "2026-03-25", 0),   # after delivery
        ("2026-03-11", "2026-03-20", 10),  # exactly the late window
        ("2026-03-12", "2026-03-13", 2),   # strictly inside
    ],
)
def test_relief_days(start, end, expected):
    assert dp.relief_days(DUE, DELIVERED, (D(start), D(end))) == expected


def test_relief_without_period_or_delay_is_zero():
    assert dp.relief_days(DUE, DELIVERED, None) == 0
    assert dp.relief_days(DUE, DUE, (D("2026-03-01"), D("2026-03-30"))) == 0


@pytest.mark.parametrize(
    "days, rate, cap, expected",
    [(0, 50, 2000, 0), (4, 50, 2000, 200), (40, 50, 2000, 2000), (41, 50, 2000, 2000), (1, 50, 30, 30)],
)
def test_penalty_bps_is_capped(days, rate, cap, expected):
    assert dp.penalty_bps_for(days, rate, cap) == expected


def test_penalty_amount_uses_integer_division():
    assert dp.penalty_amount(1_000_000, 450) == 45_000
    assert dp.penalty_amount(1999, 1) == 0
    assert dp.penalty_amount(10_000, 10_000) == 10_000


def test_terms_validation():
    assert dp.validate_terms("2026-03-10", "2026-03-20", 50, 2000, 1000) == (DUE, DELIVERED)
    assert dp.validate_terms("2026-03-10", "2026-03-01", 50, 2000, 0) == (DUE, D("2026-03-01"))
    for bad in [
        ("2026-03-10", "2026-02-30", 50, 2000, 1000),
        ("bad", "2026-03-20", 50, 2000, 1000),
        ("2026-03-10", "2026-03-20", 0, 2000, 1000),
        ("2026-03-10", "2026-03-20", 10001, 2000, 1000),
        ("2026-03-10", "2026-03-20", 50, 0, 1000),
        ("2026-03-10", "2026-03-20", 50, 10001, 1000),
        ("2026-03-10", "2026-03-20", True, 2000, 1000),
        ("2026-03-10", "2026-03-20", 50, 2000, -1),
        ("2026-03-10", "2026-03-20", 50.5, 2000, 1000),
    ]:
        with pytest.raises(ValueError, match="BAD_TERMS"):
            dp.validate_terms(*bad)


# ---- model answer ---------------------------------------------------------

CL = dp.parse_clauses(CLAUSES)
SENT = [
    "Notice of force majeure.",                                   # 1
    "The port authority closed the port.",                        # 2
    "The closure ran from 2026-03-15 to 2026-03-30.",             # 3
    "Our fuel costs also rose.",                                  # 4
    "Again the closure ran from 2026-03-15 to 2026-03-30.",       # 5
    "Vague words about delays, no dates.",                        # 6
]


def raw(answer="MATCH", clause=2, cause=2, period=3):
    return {"answer": answer, "clause": clause, "cause_sentence": cause, "period_sentence": period}


def test_valid_answer_is_normalised():
    assert dp.parse_model_answer(raw(), CL, len(SENT)) == raw()


@pytest.mark.parametrize(
    "obj",
    [
        None,
        [],
        "MATCH",
        {"answer": "MATCH", "clause": 2, "cause_sentence": 2},  # missing key
        dict(raw(), extra=1),                                    # extra key
        raw(answer="match"),
        raw(answer="MAYBE"),
        raw(answer=["MATCH"]),
        raw(clause=True),
        raw(clause=None),
        raw(clause="two"),
        raw(clause=2.5),
        raw(cause=[1]),
    ],
)
def test_garbage_answer_is_none(obj):
    assert dp.parse_model_answer(obj, CL, len(SENT)) is None


def test_numbers_are_coerced_from_strings_and_whole_floats():
    got = dp.parse_model_answer(raw(clause="2", cause=2.0, period=" 3 "), CL, len(SENT))
    assert got == raw()


@pytest.mark.parametrize(
    "obj",
    [
        raw(clause=3),    # untagged clause number
        raw(clause=4),    # does not exist
        raw(clause=0),
        raw(cause=0),
        raw(cause=7),     # out of range
        raw(cause=-1),
        raw(period=7),
        raw(period=-1),
    ],
)
def test_match_with_bad_references_becomes_unclear(obj):
    assert dp.parse_model_answer(obj, CL, len(SENT)) == raw("UNCLEAR", 0, 0, 0)


def test_non_match_answers_drop_their_references():
    assert dp.parse_model_answer(raw("NO_MATCH", 5, 4, 3), CL, len(SENT)) == raw("NO_MATCH", 0, 0, 0)
    assert dp.parse_model_answer(raw("UNCLEAR", 9, 9, 9), CL, len(SENT)) == raw("UNCLEAR", 0, 0, 0)


def test_period_sentence_zero_gives_no_period():
    d = dp.derive(raw(period=0), CL, SENT)
    assert d["kind"] == "EVENT" and d["period"] is None


def test_derive_reads_kind_and_period_from_code_not_model():
    d = dp.derive(raw(clause=5, cause=4, period=0), CL, SENT)
    assert d["kind"] == "EXCLUDED"
    d = dp.derive(raw(), CL, SENT)
    assert d["period"] == (D("2026-03-15"), D("2026-03-30"))
    d = dp.derive(raw(period=6), CL, SENT)  # sentence without two dates
    assert d["period"] is None


# ---- verdict --------------------------------------------------------------


def verdict(answer, due="2026-03-10", delivered="2026-03-20", rate=50, cap=2000):
    return dp.decide(dp.derive(answer, CL, SENT), D(due), D(delivered), rate, cap)


def test_no_delay_ignores_the_model():
    r = verdict(raw("UNCLEAR", 0, 0, 0), delivered="2026-03-10")
    assert r["verdict"] == "NO_DELAY" and r["penalty_bps"] == 0 and r["delay_days"] == 0
    assert verdict(raw(), delivered="2026-03-01")["verdict"] == "NO_DELAY"


def test_unclear_is_undetermined_and_charges_nothing():
    r = verdict(raw("UNCLEAR", 0, 0, 0))
    assert r["verdict"] == "UNDETERMINED" and r["penalty_bps"] == 0 and r["delay_days"] == 10


def test_event_without_a_readable_period_is_undetermined():
    assert verdict(raw(period=0))["verdict"] == "UNDETERMINED"
    assert verdict(raw(period=6))["verdict"] == "UNDETERMINED"


def test_no_match_means_full_penalty():
    r = verdict(raw("NO_MATCH", 0, 0, 0))
    assert (r["verdict"], r["penalty_days"], r["penalty_bps"]) == ("FULL_PENALTY", 10, 500)


def test_excluded_clause_means_full_penalty():
    r = verdict(raw(clause=5, cause=4, period=0))
    assert (r["verdict"], r["relief_days"], r["penalty_bps"]) == ("FULL_PENALTY", 0, 500)


def test_full_relief():
    # the event period (03-15..03-30) is moved to cover 03-11..03-20
    sent = list(SENT)
    sent[2] = "The closure ran from 2026-03-05 to 2026-03-25."
    derived = dp.derive(raw(), CL, sent)
    r = dp.decide(derived, DUE, DELIVERED, 50, 2000)
    assert (r["verdict"], r["relief_days"], r["penalty_days"], r["penalty_bps"]) == ("FULL_RELIEF", 10, 0, 0)


def test_partial_relief():
    r = verdict(raw())  # period 03-15..03-30 covers 15..20 = 6 days
    assert (r["verdict"], r["relief_days"], r["penalty_days"], r["penalty_bps"]) == ("PARTIAL_RELIEF", 6, 4, 200)


def test_qualifying_event_outside_the_delay_gives_no_relief():
    r = verdict(raw(), due="2026-04-01", delivered="2026-04-10")
    assert (r["verdict"], r["relief_days"], r["penalty_bps"]) == ("FULL_PENALTY", 0, 450)


def test_cap_applies_to_full_penalty():
    r = verdict(raw("NO_MATCH", 0, 0, 0), delivered="2026-05-20")  # 71 late days
    assert (r["verdict"], r["delay_days"], r["penalty_bps"]) == ("FULL_PENALTY", 71, 2000)


def test_cap_applies_after_relief():
    r = verdict(raw(), delivered="2026-05-20")  # 71 late days, 16 relieved (03-15..03-30)
    assert r["relief_days"] == 16 and r["penalty_days"] == 55 and r["penalty_bps"] == 2000
    assert r["verdict"] == "PARTIAL_RELIEF"


def test_cap_boundary_is_exact():
    # 40 days * 50 bps = 2000 = cap
    r = verdict(raw("NO_MATCH", 0, 0, 0), delivered="2026-04-19")
    assert r["delay_days"] == 40 and r["penalty_bps"] == 2000


# ---- validator comparison -------------------------------------------------


def test_same_answers_agree():
    assert dp.rounds_agree(raw(), raw(), CL, SENT)


def test_different_answer_disagrees():
    assert not dp.rounds_agree(raw(), raw("NO_MATCH", 0, 0, 0), CL, SENT)
    assert not dp.rounds_agree(raw("UNCLEAR", 0, 0, 0), raw(), CL, SENT)


def test_different_clause_disagrees():
    assert not dp.rounds_agree(raw(clause=2), raw(clause=1), CL, SENT)


def test_different_sentence_numbers_with_the_same_dates_agree():
    assert dp.rounds_agree(raw(period=3), raw(period=5), CL, SENT)
    assert dp.rounds_agree(raw(cause=2), raw(cause=4), CL, SENT)


def test_different_periods_disagree():
    sent = list(SENT)
    sent[4] = "Again the closure ran from 2026-03-16 to 2026-03-30."
    assert not dp.rounds_agree(raw(period=3), raw(period=5), CL, sent)


def test_period_present_versus_missing_disagrees():
    assert not dp.rounds_agree(raw(period=3), raw(period=0), CL, SENT)
    assert not dp.rounds_agree(raw(period=3), raw(period=6), CL, SENT)


def test_garbage_from_the_leader_disagrees():
    assert not dp.rounds_agree({"answer": "MATCH"}, raw(), CL, SENT)
    assert not dp.rounds_agree(None, raw(), CL, SENT)


def test_leader_cannot_smuggle_a_made_up_clause():
    # clause 9 does not exist: the validator reads the leader's answer as UNCLEAR
    assert not dp.rounds_agree(raw(clause=9), raw(), CL, SENT)
    assert dp.rounds_agree(raw(clause=9), raw("UNCLEAR", 0, 0, 0), CL, SENT)


def test_garbage_from_my_own_model_disagrees():
    assert not dp.rounds_agree(raw(), None, CL, SENT)


# ---- boundaries pinned after the first mutation run ----------------------------


def test_month_lengths_have_exact_limits():
    assert D("2028-02-29") is not None and D("2028-02-30") is None  # leap February ends on 29
    assert D("2026-02-28") is not None and D("2026-02-29") is None
    assert D("2026-01-31") is not None and D("2026-01-32") is None
    assert D("2026-12-31") is not None


def test_highest_clause_number_is_99():
    assert dp.parse_clauses("99. [EVENT] Edge.") == {99: ("EVENT", "Edge.")}


@pytest.mark.parametrize("rate, cap", [(1, 1), (10000, 10000), (1, 10000), (10000, 1)])
def test_terms_accept_the_exact_limits(rate, cap):
    assert dp.validate_terms("2026-03-10", "2026-03-20", rate, cap, 0) == (DUE, DELIVERED)


@pytest.mark.parametrize("cause, period", [(1, 0), (6, 0), (1, 6), (6, 6), (3, 1)])
def test_match_references_are_valid_up_to_the_limits(cause, period):
    got = dp.parse_model_answer(raw(cause=cause, period=period), CL, len(SENT))
    assert got == raw(cause=cause, period=period)


def test_period_in_the_first_sentence_is_read():
    sentences = ["The closure ran from 2026-03-15 to 2026-03-30.", "Second."]
    d = dp.derive(raw(clause=2, cause=2, period=1), CL, sentences)
    assert d["period"] == (D("2026-03-15"), D("2026-03-30"))
    d = dp.derive(raw(clause=2, cause=2, period=2), CL, sentences)
    assert d["period"] is None


def test_undetermined_and_no_delay_report_zero_days_everywhere():
    derived = dp.derive(raw("UNCLEAR", 0, 0, 0), CL, SENT)
    assert dp.decide(derived, DUE, DELIVERED, 50, 2000) == {
        "verdict": "UNDETERMINED", "delay_days": 10, "relief_days": 0, "penalty_days": 0, "penalty_bps": 0,
    }
    assert dp.decide(derived, DUE, DUE, 50, 2000) == {
        "verdict": "NO_DELAY", "delay_days": 0, "relief_days": 0, "penalty_days": 0, "penalty_bps": 0,
    }


def test_derived_from_result_rebuilds_what_decide_needs():
    result = {
        "answer": raw(),
        "facts": {"kind": "EVENT", "period_start": "2026-03-15", "period_end": "2026-03-30", "cause_text": "x"},
    }
    assert dp.derived_from_result(result) == {
        "answer": "MATCH", "clause": 2, "kind": "EVENT", "period": (D("2026-03-15"), D("2026-03-30")),
    }
    empty = {"answer": raw("NO_MATCH", 0, 0, 0), "facts": {"kind": "", "period_start": "", "period_end": "", "cause_text": ""}}
    assert dp.derived_from_result(empty) == {"answer": "NO_MATCH", "clause": 0, "kind": None, "period": None}


def test_results_agree_needs_both_documents_for_an_ok_round():
    ok = {"status": "OK", "answer": raw(), "facts": {}}
    assert dp.results_agree(ok, ok, None, None) is False
    assert dp.results_agree(ok, ok, CL, None) is False
    assert dp.results_agree(ok, ok, None, SENT) is False
