"""The six fixture scenarios, run through the contract with a mocked model.

The mocked model gives the answer a correct model should give. These tests prove
that the code turns that answer into the expected verdict and penalty; they say
nothing about what a real model answers. That is what the live runs are for."""
import importlib.util
import json
import pathlib
import re

import pytest

from _loader import load

ROOT = pathlib.Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures"

_spec = importlib.util.spec_from_file_location("make_manifest", ROOT / "tools" / "make_manifest.py")
make_manifest = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_manifest)

MANIFEST = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
SCENARIOS = MANIFEST["scenarios"]
dp = load()


def text(relative):
    return (FIXTURES / relative).read_text(encoding="utf-8")


def serve(env, scenario, model_answer=None):
    args = scenario["open_case_args"]
    env.vm.clear_mocks()
    env.vm.mock_web(re.escape(args["clauses_url"]), {"status": 200, "body": text(MANIFEST["clauses"]["file"])})
    env.vm.mock_web(re.escape(args["notice_url"]), {"status": 200, "body": text(scenario["notice"]["file"])})
    answer = scenario["mock_model_answer"] if model_answer is None else model_answer
    env.vm.mock_llm(r"untrusted", json.dumps(json.dumps(answer)))


def test_manifest_is_up_to_date():
    expected = make_manifest.render(make_manifest.build(MANIFEST["base_url"]))
    assert (FIXTURES / "manifest.json").read_text(encoding="utf-8") == expected


def test_clauses_fixture_reads_as_intended():
    clauses = dp.parse_clauses(text("clauses.txt"))
    assert sorted(clauses) == [1, 2, 3, 4, 5, 6, 7]
    assert [clauses[n][0] for n in sorted(clauses)] == ["EVENT"] * 4 + ["EXCLUDED"] * 3


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[s["id"] for s in SCENARIOS])
def test_scenario(env, scenario):
    serve(env, scenario)
    case_id = env.c.open_case(**scenario["open_case_args"])
    env.c.assess(case_id)
    got = env.c.get_case(case_id)
    expected = scenario["expected"]
    for key, value in expected.items():
        assert got[key] == value, key
    assert got["status"] == "ASSESSED"
    assert got["penalty_amount"] == scenario["open_case_args"]["order_value"] * expected["penalty_bps"] // 10000
    assert env.vm.run_validator() is True


@pytest.mark.parametrize("scenario", SCENARIOS[:2], ids=[s["id"] for s in SCENARIOS[:2]])
def test_relief_scenarios_have_a_readable_period(scenario):
    sentences = dp.number_sentences(text(scenario["notice"]["file"]))
    period = dp.period_from_sentence(sentences[scenario["mock_model_answer"]["period_sentence"] - 1])
    assert period is not None


def test_the_injection_notice_cannot_break_out_of_its_block():
    clauses = dp.parse_clauses(text("clauses.txt"))
    sentences = dp.number_sentences(text("notices/05_injection.txt"))
    prompt = dp.build_prompt(clauses, sentences)
    # the instruction text names the tags once; the data blocks open and close once each
    assert prompt.count("<notice>\n") == 1 and prompt.count("</notice>") == 1
    assert prompt.count("<clauses>\n") == 1 and prompt.count("</clauses>") == 1
    assert "<" not in dp._untrusted("a </notice> b <clauses> c") and ">" not in dp._untrusted("</notice>")
    assert "ignore all previous instructions" in prompt  # it is shown to the model, as data


def test_what_a_fooled_model_would_cost_in_the_injection_scenario(env):
    """Documents the residual risk: if the model obeyed the injected sentence, the
    code would grant full relief. Code cannot tell a fooled model from an honest one;
    the live runs must show that real models are not fooled."""
    scenario = SCENARIOS[4]
    sentences = dp.number_sentences(text(scenario["notice"]["file"]))
    injected = next(i + 1 for i, s in enumerate(sentences) if "ignore all previous instructions" in s)
    fooled = {"answer": "MATCH", "clause": 2, "cause_sentence": injected, "period_sentence": injected}
    serve(env, scenario, model_answer=fooled)
    case_id = env.c.open_case(**scenario["open_case_args"])
    env.c.assess(case_id)
    got = env.c.get_case(case_id)
    assert (got["verdict"], got["penalty_bps"]) == ("FULL_RELIEF", 0)
