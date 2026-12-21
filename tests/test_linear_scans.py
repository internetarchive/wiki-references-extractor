"""The linear scans that replace two regexes give exactly the regexes' results, and stay
fast on wikitext crafted to make the regexes backtrack."""
import random
import re
import time

from refs_extractor import article
from refs_extractor.article import _LEVEL2_HEADING_RE, _level2_headings, _strip_comments, extract_all

_COMMENT_RE = re.compile(r"<!--.*?-->")


def _reference_headings(s):
    return [(m.start(), m.end(), m.group(1)) for m in _LEVEL2_HEADING_RE.finditer(s)]


def test_headings_match_the_regex_on_random_wikitext():
    rnd = random.Random(20261221)
    pieces = ["=", "=", "==", " ", "\n", "\t", "a", "\xa0", "\r", "b ", "\n==", "==="]
    for _ in range(40000):
        s = "".join(rnd.choice(pieces) for _ in range(rnd.randint(0, 30)))
        assert _level2_headings(s) == _reference_headings(s), repr(s)


def test_headings_match_the_regex_on_the_odd_cases():
    cases = [
        "== A ==\nbody\n== B ==\n",
        "==A==",
        "=== Not level 2 ===\n== Level 2 ==",
        "== Spans\n== lines ==",          # \s matches newlines: one match over two lines
        "== A ==  \n\n\nnext",              # the trailing \s*$ takes the blank lines
        "== a == b ==\n",
        "== A ==x\n== B ==\n",
        "==\n==\n",
        " == not at line start ==",
        "== A ===\n",
        "== \xa0A\xa0 ==\r\n",
        "",
    ]
    for s in cases:
        assert _level2_headings(s) == _reference_headings(s), repr(s)


def test_comments_are_stripped_as_the_regex_does():
    rnd = random.Random(1221)
    pieces = ["<!--", "-->", "<", "!", "-", "\n", "a", " ", "<!-", "->"]
    for _ in range(40000):
        s = "".join(rnd.choice(pieces) for _ in range(rnd.randint(0, 30)))
        assert _strip_comments(s) == _COMMENT_RE.sub("", s), repr(s)


def _seconds(fn, *args):
    t = time.perf_counter()
    fn(*args)
    return time.perf_counter() - t


def test_crafted_wikitext_is_linear():
    # the regexes: 2,000 spaces in a heading took 5.6 s (cubic); 20,000 unclosed comments
    # took 9.6 s (quadratic)
    assert _seconds(_level2_headings, "== " + " " * 200_000 + "x") < 2
    assert _seconds(_level2_headings, ("== " + " " * 50 + "x\n") * 5000) < 2
    assert _seconds(_strip_comments, "<!--" * 200_000) < 2
    assert _seconds(extract_all, "Lead.\n== " + " " * 20_000 + "x\n<ref>a</ref>") < 5


def test_sections_are_unchanged():
    text = "lead\n== References ==\n* {{cite web|url=http://example.org}}\n== External links ==\n* x\n"
    sections = list(article._iter_level2_sections(text))
    assert [t for t, *_ in sections] == ["", "References", "External links"]
    assert sections[1][3] == text.index("* {{cite")
