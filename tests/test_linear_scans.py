"""The linear scans that replace two regexes give exactly the regexes' results, and stay
fast on wikitext crafted to make the regexes backtrack."""
import random
import re
import time

from refs_extractor import article
from refs_extractor.article import (
    _LEVEL2_HEADING_RE,
    _extract_list_items_with_offsets,
    _find_comment_spans,
    _level2_headings,
    _span_contains,
    _strip_comments,
    _template_ends,
    extract_all,
)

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


def test_a_position_is_found_in_the_comments_that_hold_it():
    rnd = random.Random(1222)
    pieces = ["<!--", "-->", "a", "<!-- b -->"]
    for _ in range(4000):
        s = "".join(rnd.choice(pieces) for _ in range(rnd.randint(0, 20)))
        spans = _find_comment_spans(s)
        for pos in range(len(s) + 1):
            assert _span_contains(pos, spans) == any(a <= pos < b for a, b in spans), (s, pos)


def _template_end(s, start):
    """The balanced-brace scan from one ``{{``, kept as the specification."""
    depth, k = 0, start
    while k < len(s) - 1:
        if s.startswith("{{", k):
            depth += 1
            k += 2
        elif s.startswith("}}", k):
            depth -= 1
            k += 2
            if depth == 0:
                return k
        else:
            k += 1
    return None


def test_template_ends_match_a_scan_from_each_start():
    rnd = random.Random(12221)
    pieces = ["{", "{{", "}", "}}", "a", "{{sfn|", "\n"]
    for _ in range(20000):
        s = "".join(rnd.choice(pieces) for _ in range(rnd.randint(0, 25)))
        ends = _template_ends(s)
        start = s.find("{{")
        while start != -1:
            assert ends.get(start) == _template_end(s, start), (s, start)
            start = s.find("{{", start + 2)


def _list_items(s):
    """List items as before: braces counted again over the whole item at each line."""
    items, current = [], None
    pos = 0
    for line in s.split("\n") if s else []:
        unclosed = current is not None and sum(
            1 if b == "{{" else -1 for b in re.findall(r"\{\{|\}\}", s[current[0]:current[1]])
        ) > 0
        if line.startswith(("*", "#")):
            items += [current] if current else []
            current = (pos, pos + len(line))
        elif current and (line.startswith(" ") or unclosed) and pos < len(s):
            current = (current[0], pos + len(line))
        elif not line.startswith(" ") and pos < len(s):
            items += [current] if current else []
            current = None
        pos += len(line) + 1
    items += [current] if current else []
    return [(s[a:b], a, b) for a, b in items]


def test_list_items_match_a_recount_at_each_line():
    rnd = random.Random(122212)
    pieces = ["* ", "# ", "\n", "\n", " ", "{{", "}}", "{", "}", "a", "|b"]
    for _ in range(20000):
        s = "".join(rnd.choice(pieces) for _ in range(rnd.randint(0, 25)))
        assert _extract_list_items_with_offsets(s, 0) == _list_items(s), repr(s)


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
    # quadratic before: a 10,000-line list item took 6.9 s, 8,000 unclosed {{sfn 6.4 s, and
    # 20,000 comments with 20,000 templates 4.0 s
    assert _seconds(extract_all, "<!---->" * 100_000 + "{{a}}" * 100_000) < 5
    assert _seconds(extract_all, "<ref>a " * 60_000) < 5
    assert _seconds(extract_all, "* {{a\n" + "|b=c\n" * 100_000) < 5
    assert _seconds(extract_all, "{{sfn|a" * 40_000) < 5
    assert _seconds(extract_all, "[https://a.example/ " * 60_000) < 5


def test_sections_are_unchanged():
    text = "lead\n== References ==\n* {{cite web|url=http://example.org}}\n== External links ==\n* x\n"
    sections = list(article._iter_level2_sections(text))
    assert [t for t, *_ in sections] == ["", "References", "External links"]
    assert sections[1][3] == text.index("* {{cite")
