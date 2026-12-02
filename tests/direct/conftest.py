import hashlib
import json

import pytest

CONTRACT = "contracts/delay_penalty.py"

CLAUSES_URL = "https://docs.example/clauses.txt"
NOTICE_URL = "https://docs.example/notice.txt"

CLAUSES_TXT = (
    "Supply agreement, section 9 (fictional).\n"
    "1. [EVENT] Natural disaster such as flood or earthquake.\n"
    "2. [EVENT] Closure of a port or border by a public authority.\n"
    "5. [EXCLUDED] Increase in fuel prices.\n"
    "6. [EXCLUDED] Shortage of drivers.\n"
)

NOTICE_TXT = (
    "Notice of delay for order 17.\n"
    "The port authority closed the port.\n"
    "The closure ran from 2026-03-15 to 2026-03-30.\n"
    "Our fuel costs also rose.\n"
)
# sentences: 1 Notice.. 2 closed 3 dates 4 fuel

RATE, CAP, VALUE = 50, 2000, 1_000_000
DUE, DELIVERED = "2026-03-10", "2026-03-20"


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def answer(kind="MATCH", clause=2, cause=2, period=3):
    return {"answer": kind, "clause": clause, "cause_sentence": cause, "period_sentence": period}


class Env:
    def __init__(self, vm, contract, owner):
        self.vm = vm
        self.c = contract
        self.owner = owner
        self.clauses = CLAUSES_TXT
        self.notice = NOTICE_TXT
        self.llm_answer = answer()

    # -- external world --
    def serve(self, clauses=None, notice=None, clauses_status=200, notice_status=200):
        self.vm.clear_mocks()
        if clauses is not None:
            self.clauses = clauses
        if notice is not None:
            self.notice = notice
        self.vm.mock_web(r"docs\.example/clauses", {"status": clauses_status, "body": self.clauses})
        self.vm.mock_web(r"docs\.example/notice", {"status": notice_status, "body": self.notice})
        # the v0.4 SDK wants text from the model: the mock must be JSON-encoded twice
        self.vm.mock_llm(r"untrusted", json.dumps(json.dumps(self.llm_answer)))

    def say(self, ans):
        """What the model will answer from now on (any JSON-serialisable value)."""
        self.llm_answer = ans
        self.serve()

    # -- contract calls --
    def open(self, **over):
        args = dict(
            clauses_url=CLAUSES_URL,
            clauses_sha256=sha(CLAUSES_TXT),
            notice_url=NOTICE_URL,
            notice_sha256=sha(NOTICE_TXT),
            due_date=DUE,
            delivered_date=DELIVERED,
            rate_bps=RATE,
            cap_bps=CAP,
            order_value=VALUE,
        )
        args.update(over)
        return self.c.open_case(**args)


@pytest.fixture
def env(direct_vm, direct_deploy, direct_alice):
    direct_vm.sender = direct_alice
    contract = direct_deploy(CONTRACT)
    e = Env(direct_vm, contract, direct_alice)
    e.serve()
    return e
