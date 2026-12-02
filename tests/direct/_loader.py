"""Load contracts/delay_penalty.py as a plain module for pure-logic tests.

The contract file imports the GenLayer SDK, which only exists inside the
direct-mode environment, so the SDK path is set up the same way direct_deploy
does it. The SDK allows one contract class per process, so the class this
loader registers is released again: direct_deploy must be able to load its own."""
import pathlib
import sys

CONTRACT = pathlib.Path(__file__).resolve().parents[2] / "contracts" / "delay_penalty.py"

_cached = None


def load():
    global _cached
    if _cached is None:
        from gltest.direct.loader import load_contract_class
        from gltest.direct.vm import VMContext

        load_contract_class(CONTRACT, VMContext())
        sys.modules["genlayer.contract"].__known_contract__ = None
        _cached = sys.modules["_contract_delay_penalty"]
    return _cached
