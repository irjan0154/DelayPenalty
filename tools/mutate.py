#!/usr/bin/env python3
"""Small mutation test for the pure logic of contracts/delay_penalty.py.

Each mutant changes one operator or number on one line; the suite must fail.
A mutant that survives means the tests do not pin that behaviour (or the change
is equivalent: every survivor is read by hand and explained in docs/MUTATION.md).

    python tools/mutate.py --workers 2 --out mutation_report.json

Regions (by marker comments in the contract) and the tests that guard them:
  dates .. inputs               -> tests/direct/test_pure.py
  facts .. contract (verdict glue) -> tests/direct/test_pure.py tests/direct/test_validator.py
The verdict, interval and comparison functions live in the first region
(arithmetic, parse, decide, rounds_agree)."""
import argparse
import concurrent.futures
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONTRACT = "contracts/delay_penalty.py"

REGIONS = [
    ("# ---- dates", "# ---- inputs", ["tests/direct/test_pure.py"]),
    ("# ---- facts the code takes out", "# ---- contract", ["tests/direct/test_pure.py", "tests/direct/test_validator.py"]),
]

SWAPS = [
    (" <= ", " < "), (" < ", " <= "), (" >= ", " > "), (" > ", " >= "),
    (" == ", " != "), (" != ", " == "),
    (" + ", " - "), (" - ", " + "), (" * ", " + "), (" // ", " * "),
    (" and ", " or "), (" or ", " and "),
    ("True", "False"), ("False", "True"),
    ("not ", ""),
]
NUMBER = re.compile(r"(?<![\w\"'.\[])([0-9]+)(?![\w\"'.])")


def mutable_line(line):
    s = line.strip()
    if not s or s.startswith("#") or s.startswith('"""') or s.startswith("def ") or s.startswith("class "):
        return False
    if s.startswith(("_ISO", "_SHA", "_HOST", "_IPV4", "_CLAUSE", "ANSWER", "KIND", "VERDICT", "import ", "from ")):
        return False
    return True


def mutants_for(lines, lo, hi):
    in_doc = False
    for i in range(lo, hi):
        line = lines[i]
        if line.count('"""') % 2 == 1:
            in_doc = not in_doc
            continue
        if in_doc or not mutable_line(line):
            continue
        code = line.split("  #")[0]
        for a, b in SWAPS:
            idx = code.find(a)
            while idx != -1:
                if code.count('"', 0, idx) % 2 == 0 and code.count("'", 0, idx) % 2 == 0:
                    yield i, line, code[:idx] + b + code[idx + len(a):] + line[len(code):]
                idx = code.find(a, idx + 1)
        for m in NUMBER.finditer(code):
            if code.count('"', 0, m.start()) % 2 == 0:
                n = int(m.group(1))
                yield i, line, code[: m.start()] + str(n + 1) + code[m.end():] + line[len(code):]


def collect():
    lines = (ROOT / CONTRACT).read_text(encoding="utf-8").split("\n")
    out = []
    for start, end, tests in REGIONS:
        lo = next(i for i, l in enumerate(lines) if l.startswith(start))
        hi = next(i for i, l in enumerate(lines) if l.startswith(end) and i > lo)
        for i, orig, mutated in mutants_for(lines, lo, hi):
            if mutated != orig:
                out.append({"line": i + 1, "original": orig.strip(), "mutated": mutated.strip(), "tests": tests, "text": mutated})
    return lines, out


def run_one(work, lines, m):
    target = work / CONTRACT
    new = list(lines)
    new[m["line"] - 1] = m["text"]
    src = "\n".join(new)
    try:
        compile(src, CONTRACT, "exec")
    except SyntaxError:
        return "invalid"
    target.write_text(src, encoding="utf-8")
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *m["tests"]],
            cwd=work, capture_output=True, text=True, timeout=240,
        )
        return "killed" if r.returncode != 0 else "SURVIVED"
    except subprocess.TimeoutExpired:
        return "killed"  # a hang counts as detected
    finally:
        target.write_text("\n".join(lines), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", default="mutation_report.json")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="", help="report.json: rerun only the mutants that survived there")
    args = ap.parse_args()
    lines, mutants = collect()
    if args.only:
        old = json.loads(pathlib.Path(args.only).read_text(encoding="utf-8"))["mutants"]
        keep = {(m["line"], m["mutated"]) for m in old if m["result"] == "SURVIVED"}
        mutants = [m for m in mutants if (m["line"], m["mutated"]) in keep]
    if args.limit:
        mutants = mutants[: args.limit]
    print("mutants:", len(mutants), flush=True)
    base = pathlib.Path(tempfile.mkdtemp(prefix="mut-"))
    works = []
    for w in range(args.workers):
        d = base / ("w%d" % w)
        shutil.copytree(ROOT, d, ignore=shutil.ignore_patterns("artifacts", "__pycache__", ".pytest_cache", "mutation_report.json"))
        works.append(d)
    results = [None] * len(mutants)

    def worker(w):
        for k in range(w, len(mutants), args.workers):
            results[k] = run_one(works[w], lines, mutants[k])
            print(k + 1, "/", len(mutants), results[k], "line", mutants[k]["line"], flush=True)

    with concurrent.futures.ThreadPoolExecutor(args.workers) as ex:
        list(ex.map(worker, range(args.workers)))
    report = []
    for m, r in zip(mutants, results):
        report.append({k: m[k] for k in ("line", "original", "mutated")} | {"result": r})
    tally = {}
    for r in results:
        tally[r] = tally.get(r, 0) + 1
    pathlib.Path(args.out).write_text(json.dumps({"tally": tally, "mutants": report}, indent=2) + "\n", encoding="utf-8")
    print("tally:", tally)
    shutil.rmtree(base, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
