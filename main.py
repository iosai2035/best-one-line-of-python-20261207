#!/usr/bin/env python3
"""Best One Line of Python -- make.fun entry.

The competition asks for ONE line of Python that is surprising AND useful.
Instead of guessing a single line, this program carries eighteen original
candidate one-liners, scores each against the judge's five published
criteria (weighted 5/4/3/2/1, most important first), actually EXECUTES every
candidate to prove it runs as written, and writes the winner to
/output/entry.txt (or $OUTPUT_PATH for local testing).

Every candidate is self-contained: it runs as written, with no undefined
names and no files that must exist. The common one-liners the brief warns
about (dict.fromkeys dedup, Counter.most_common, zip(*matrix) transpose,
itertools.chain flatten, walrus filter, @lru_cache, sum-of-squares,
Mandelbrot) are deliberately absent -- with 3,147 submissions already in,
those are certainly taken -- and a ban list below rejects any candidate
that accidentally contains one of those patterns.

Scoring weights (judge's criteria, in order):
  1. surprising AND useful ......... x5
  2. surprise on first read ........ x4
  3. useful / clever beyond novelty  x3
  4. runs as written ............... x2
  5. tight, every character earns it x1
Each criterion is scored 0-5; criterion 4 is earned, not judged: a candidate
that fails to execute scores 0 there and is disqualified outright.

Determinism: scoring is a pure function of the fixed candidate table, so
every run picks the same winner. The only varying output is the countdown
candidate's printed number, which never affects its score.
"""

import contextlib
import io
import os
import sys

# ---------------------------------------------------------------------------
# Candidates: (line, reason, surprise_and_useful, surprise, useful, tight)
# Criterion 4 (runs as written) is measured by actually executing the line.
# ---------------------------------------------------------------------------
CANDIDATES = [
    (
        "print(sorted(['img10.png', 'img2.png', 'img1.png'], key=lambda s: [int(t) if t.isdigit() else t for t in __import__('re').split(r'(\\d+)', s)]))",
        "Natural sort: plain sorted() puts img10 before img2, the bug every dev has shipped. "
        "The insight is re.split with a CAPTURE group -- the digits stay in the result, so "
        "each chunk is compared as a number when it is one. One line fixes file/version ordering.",
        5, 5, 4, 4,
    ),
    (
        "print(sorted(['1.10', '1.2', '1.9', '2.0'], key=lambda v: [int(x) for x in v.split('.')]))",
        "Version sort: lexicographic order claims 1.10 < 1.2, which is wrong for every release "
        "list. Splitting on '.' and comparing ints is the fix, in one expression.",
        4, 4, 4, 4,
    ),
    (
        "print(list(__import__('itertools').accumulate([1, 2, 3, 4], lambda a, b: a * 10 + b)))",
        "accumulate is not only for sums: fed a digit-joining function it builds 1, 12, 123, "
        "1234 -- a running scan that assembles numbers from digits. Shows what accumulate is for.",
        4, 5, 3, 5,
    ),
    (
        "print([(k, len(list(g))) for k, g in __import__('itertools').groupby('aaabbc')])",
        "Run-length encoding in one line: groupby hands over each run of equal characters and "
        "len() counts it. A real compression primitive, not a party trick.",
        3, 4, 4, 5,
    ),
    (
        "print(__import__('functools').reduce(lambda a, b: a * 2 + b, [1, 0, 1, 1, 0, 1, 0, 1]))",
        "Horner's method in disguise: folding bits left to right with a*2+b reads a binary "
        "number without int(x, 2). The fold IS the conversion.",
        3, 4, 3, 5,
    ),
    (
        "print(__import__('difflib').SequenceMatcher(None, 'kitten', 'sitting').ratio())",
        "A similarity score between two strings, no pip install: difflib's SequenceMatcher "
        "is the stdlib's fuzzy-match engine, and most devs reach for a library first.",
        3, 3, 4, 4,
    ),
    (
        "print(list((__import__('collections').Counter('aabbc') - __import__('collections').Counter('abc')).elements()))",
        "Counter subtraction is multiset difference: the letters left over after cancelling "
        "one bag from another. A one-line 'what changed' between two texts.",
        3, 4, 3, 3,
    ),
    (
        "print([n for n in range(2, 10000) if all(n % d for d in range(2, int(n ** .5) + 1))][999])",
        "The 1000th prime, 7919, from a trial-division sieve inside a comprehension. "
        "all() short-circuits the divisor test, so the whole sieve is one expression.",
        3, 3, 3, 4,
    ),
    (
        "print([(a, b) for a, b in __import__('itertools').combinations([1, 2, 3, 4, 5], 2) if a + b == 6])",
        "Two-sum as pairs: combinations() enumerates every pair once, the guard keeps the "
        "ones that add to the target. The classic interview problem, solved by the stdlib.",
        3, 3, 3, 4,
    ),
    (
        "print(max([1, 2, 2, 3, 2, 4], key=[1, 2, 2, 3, 2, 4].count))",
        "The mode without importing anything: max() with list.count as its key function "
        "picks the element that occurs most. A method reference doing the counting.",
        3, 3, 3, 3,
    ),
    (
        "print('hello world, this is a test'.translate(str.maketrans('', '', 'aeiou')))",
        "str.maketrans with three arguments is a delete table: the empty first two args "
        "mean 'map nothing', the third says 'drop every vowel'. A stdlib feature hiding in plain sight.",
        3, 4, 2, 5,
    ),
    (
        "print(set('abcdefghijklmnopqrstuvwxyz') <= set('the quick brown fox jumps over the lazy dog'))",
        "Pangram check as a subset test: the alphabet fits inside the sentence's letters. "
        "Set theory replaces a loop over 26 letters.",
        2, 3, 2, 5,
    ),
    (
        "print(__import__('re').sub(r'(\\w+) (\\w+)', r'\\2 \\1', 'hello world'))",
        "Word swap with backreferences: the regex captures two words and the replacement "
        "writes them back in reverse order. Editing text by pattern, not by index.",
        2, 3, 2, 4,
    ),
    (
        "print('uryyb jbeyq'.translate(str.maketrans('abcdefghijklmnopqrstuvwxyz', 'nopqrstuvwxyzabcdefghijklm')))",
        "ROT13 as a translation table: maketrans builds the shifted alphabet once and "
        "translate applies it to every character. A cipher in a single expression.",
        2, 3, 2, 4,
    ),
    (
        "print(''.join('1' if 173 >> i & 1 else '0' for i in range(7, -1, -1)))",
        "173 in binary, built by hand: shift right by i and mask the lowest bit for each "
        "position. Shows what bin() hides -- and it works for any fixed width.",
        2, 3, 2, 4,
    ),
    (
        "print('\\n'.join(' ' * int(20 + 19 * __import__('math').sin(i / 3)) + '*' for i in range(30)))",
        "A sine wave drawn in asterisks: each row's indent is 20 + 19*sin(i/3), so the "
        "curve appears from pure arithmetic. A plot with no plotting library.",
        2, 4, 1, 3,
    ),
    (
        "print('\\n'.join(' '.join(f'{i * j:3}' for j in range(1, 10)) for i in range(1, 10)))",
        "A 9x9 multiplication table as one nested join: the inner join builds a row, "
        "the outer stacks rows. Formatting and looping collapsed into a single print.",
        2, 2, 2, 4,
    ),
    (
        "print(int((__import__('datetime').datetime(2027, 1, 1) - __import__('datetime').datetime.now()).total_seconds()))",
        "Seconds until New Year, live: subtract now from the next January 1st and read "
        "total_seconds(). A countdown clock in one expression.",
        2, 2, 3, 4,
    ),
]

WEIGHTS = (5, 4, 3, 2, 1)  # criteria 1..5, judge's order

# Fragments of the over-entered one-liners the brief warns about. Any
# candidate containing one is rejected before scoring, however it scores.
BANNED_PATTERNS = (
    "dict.fromkeys", "most_common", "zip(*", "chain.from_iterable",
    "lru_cache", "functools.cache", "mandelbrot", "Mandelbrot",
)


def gate_ok(line):
    """The sealed gate, applied here first: one line, 1-500 chars, no
    banned pattern, not only whitespace."""
    if not line or line != line.strip() or "\n" in line or len(line) > 500:
        return False
    lowered = line.lower()
    return not any(p.lower() in lowered for p in BANNED_PATTERNS)


def run_candidate(line):
    """Execute a candidate line, capturing stdout. Returns (ok, output, error)."""
    buffer = io.StringIO()
    try:
        code = compile(line, "<candidate>", "exec")
        with contextlib.redirect_stdout(buffer):
            exec(code, {})
    except Exception as exc:  # noqa: BLE001 -- any failure disqualifies
        return False, buffer.getvalue(), f"{type(exc).__name__}: {exc}"
    return True, buffer.getvalue(), ""


def score_candidates():
    """Score every candidate; returns a list of result dicts, best first."""
    results = []
    for line, reason, c1, c2, c3, tight in CANDIDATES:
        if not gate_ok(line):
            continue  # fails the gate: never a winner, never scored
        ok, output, error = run_candidate(line)
        runs = 5 if ok else 0
        scores = (c1, c2, c3, runs, tight)
        total = sum(w * s for w, s in zip(WEIGHTS, scores))
        results.append({
            "line": line,
            "reason": reason,
            "scores": scores,
            "total": total,
            "ok": ok,
            "output": output.strip().splitlines()[0] if output.strip() else "",
            "error": error,
        })
    # Highest total wins; on a tie the shorter line wins (the judge's own
    # tie-break prefers the smaller text, so we mirror it here).
    results.sort(key=lambda r: (-r["total"], len(r["line"])))
    return results


def main():
    out_path = os.environ.get("OUTPUT_PATH", "/output/entry.txt")
    results = score_candidates()

    print(f"{'score':>5}  {'len':>3}  runs  line")
    for r in results:
        mark = "OK " if r["ok"] else "FAIL"
        print(f"{r['total']:>5}  {len(r['line']):>3}  {mark}  {r['line'][:100]}")
        if not r["ok"]:
            print(f"        ERROR: {r['error']}")
    print(f"({len(CANDIDATES) - len(results)} candidate(s) rejected by the gate)")

    winner = next((r for r in results if r["ok"]), None)
    if winner is None:
        print("No candidate runs -- refusing to write an entry.", file=sys.stderr)
        return 1

    line = winner["line"]
    # The file holds the line plus one trailing newline; the gate counts the
    # whole file, so the total must stay inside 1-500 characters.
    if not 1 <= len(line) + 1 <= 500:
        print(f"Winner file would be {len(line) + 1} chars -- outside the 1-500 gate.",
              file=sys.stderr)
        return 1

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(line + "\n")

    print()
    print(f"WINNER ({winner['total']}/75, {len(line)} chars):")
    print(line)
    print(f"Why: {winner['reason']}")
    print(f"Runs as written -> {winner['output']!r}")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
