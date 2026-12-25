"""docs/COMMANDS.md against the board: every example is run, and what is described is what is accepted, no more and no less."""
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from simboard import Board                                              # noqa: E402


def examples(doc=os.path.join("docs", "COMMANDS.md")):
    """[(section, command, 'reply' or 'error' or '', what, line number)]"""
    out, section, inside = [], "", False
    for n, line in enumerate(open(os.path.join(ROOT, doc), encoding="utf-8"), 1):
        line = line.rstrip("\n")
        if line.startswith("## "):
            section = line[3:]
        if line.startswith("```"):
            inside = not inside
            continue
        if not inside or not line.strip():
            continue
        line = re.sub(r"\s+# .*$", "", line)
        m = re.fullmatch(r"(.*?)\s*(?:(→|✗)\s*(.*?))?\s*", line)
        out.append((section, m[1], {"→": "reply", "✗": "error", None: ""}[m[2]], m[3] or "", n))
    return out


def fits(name, header):
    """Does a command's name in *LST? stand for this header?"""
    a, b = name.lstrip(":").rstrip("?").split(":"), header.lstrip(":").rstrip("?").split(":")
    return name.endswith("?") == header.endswith("?") and len(a) == len(b) and all(
        y.upper() in (x.upper(), re.match(r"[^a-z]*", x)[0]) for x, y in zip(a, b))


def like(what, got):
    """'...' stands for anything; a number with a point may be a tenth off: a converter has steps."""
    if re.fullmatch(".*".join(re.escape(x) for x in what.split("...")), got):
        return True
    a, b = what.split(","), got.split(",")
    return len(a) == len(b) and all(x == y or (re.fullmatch(r"-?\d+\.\d", x) and re.fullmatch(r"-?\d+\.\d", y) and abs(float(x) - float(y)) < 0.11) for x, y in zip(a, b))


@pytest.mark.parametrize("doc, least", [(os.path.join("docs", "COMMANDS.md"), 100), ("README.md", 9)])
def test_every_example(doc, least):
    done, last = 0, None
    with Board() as b:
        for section, cmd, kind, what, n in examples(doc):
            if section != last:
                b.do("*RST")
                last = section
            where = "%s line %d: %s" % (doc, n, cmd)
            if kind == "error":
                assert b.fails(cmd) == int(what), where
            elif kind == "reply":
                assert "?" in cmd, where
                got = b.ask(cmd)
                assert like(what, got), "%s: %s" % (where, got)
                assert not b.errors(), where
            else:
                assert "?" not in cmd, where + ": a query without its reply"
                b.do(cmd)
            done += 1
        assert done >= least and not b.breaches()


def test_described_is_accepted_and_accepted_is_described():
    text = open(os.path.join(ROOT, "docs", "COMMANDS.md"), encoding="utf-8").read()
    with Board() as b:
        names = b.ask(":LST?").split(",")
        used = {name: 0 for name in names}
        for _, line, _, _, n in examples():
            for cmd in line.split(";"):
                header = cmd.split()[0]
                hit = [x for x in names if fits(x, header)]
                assert len(hit) == 1, "line %d: %s" % (n, header)
                used[hit[0]] += 1
        # a setting and its question are described together
        missing = [x for x, k in used.items() if not k and not (x.endswith("?") and used.get(x[:-1])) and x not in text]
        assert not missing, "not in COMMANDS.md: %s" % missing
        for name in names:                          # and each is really known, in all its forms
            if name == ":SYSTem:BOOTloader":
                continue
            for form in (name, re.sub("[a-z]", "", name), name.lower()):
                b.send(form + " ,")                 # a parameter that cannot be right: any error but "undefined header"
                e = [c for c, _ in b.errors()]
                assert e and -113 not in e, form


def test_errors_are_explained():
    text = open(os.path.join(ROOT, "docs", "COMMANDS.md"), encoding="utf-8").read()
    source = open(os.path.join(ROOT, "firmware", "src", "errors.h")).read()
    for name, v in re.findall(r"\b(E_\w+) = (1\d\d)", source):
        assert "| %s |" % v in text, name
