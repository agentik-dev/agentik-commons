"""Packet iw4-title-strike: a struck word the title's cut split leaves no prefix in the title.

R1: a strike or an edit that moves the field a title was cut from (a request's Wants, a problem's
Happened) cuts the title again from that field as it stands. R2: the cut ends at the last whole
word inside 72 bytes; a first word longer than the bound is cut on a character's edge. R3: an edit
that types a title over the bound is cut to it. R4: `send` computes the fingerprint from the bytes
it sends.

The verb runs as rp6's tests run it: a temp HOME, a stub `gh` that records its argv and stdin, a
stub `ps` with no `claude` in it, and the typed word through `pty.fork`. Nothing here reaches the
network, runs the real `gh` or `claude`, or reads the real home. The names are made up.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_agentik_suite import LIB  # noqa: E402
from test_rp6_issue import PUBLIC, TOOL  # noqa: E402
from test_rp6_fix import FixHome  # noqa: E402
from test_iw1_request import LOGGED, RequestHome  # noqa: E402

sys.path.insert(0, str(LIB))
from agentik_suite import form, send  # noqa: E402

BOUND = form.TITLE_BYTES
BASE = "mute the meter for the "
ASKS = "%s request: " % TOOL
EDITOR = '''#!/usr/bin/python3 -I
import sys
pairs = %r
first = %r
with open(sys.argv[1]) as fh:
    text = fh.read()
for old, new in pairs:
    text = text.replace(old, new)
if first is not None:
    text = first + "\\n" + text.split("\\n", 1)[1]
with open(sys.argv[1], "w") as fh:
    fh.write(text)
'''


def split_wish(prefix):
    """A line whose `initech` the bound splits after `initec`, when it follows `prefix`."""
    n = BOUND - len(prefix.encode()) - len(BASE) - len(" initec")
    assert n > 0
    return BASE + "y" * n + " initech team"


def old_cut(prefix, text):
    """The title as 0.7.60 cut it: on a character's edge at the bound, a word split."""
    return (prefix + text).encode()[:BOUND].decode("utf-8", "ignore")[len(prefix):].strip()


class Home(RequestHome):
    pty_word = FixHome.pty_word

    def title(self):
        return self.draft().split(b"\n", 1)[0].decode()

    def set_title(self, line):
        """The draft's title line as an older version wrote it."""
        data = self.draft()
        self.put_draft(line.encode() + b"\n" + data.split(b"\n", 1)[1])
        self.assertTrue(self.reads_back(self.draft()))

    def problem(self, line, *more):
        self.stub("agentik-" + TOOL, LOGGED % os.path.join(self.home, "calls.txt"))
        name = "out-%d.txt" % len(self.drafts_made())
        with open(os.path.join(self.work, name), "w") as fh:
            fh.write(line + "\n")
        return self.issue("new", TOOL, "--output", name, *more)

    def edit(self, pairs=(), first=None):
        editor = os.path.join(self.stubs, "edit-stub")
        with open(editor, "w") as fh:
            fh.write(EDITOR % (list(pairs), first))
        os.chmod(editor, 0o755)
        return self.pty_word("edit", EDITOR=editor)

    def sent(self):
        """(title, body) of the one issue the stub gh made."""
        made = self.gh_calls("issue create")
        self.assertEqual(len(made), 1)
        argv = made[0]["argv"]
        return argv[argv.index("-t") + 1], made[0]["stdin"]

    def assert_no_prefix(self, title, text):
        """No word of the title is a cut prefix of a word: each is a whole word of `text` or a
        placeholder, so a struck word leaves nothing of itself."""
        words = set(text.split())
        self.assertNotIn("initec", title)
        for w in title.split()[1:]:
            self.assertTrue(w in words or w.rstrip(":") in ("request", "show") or w.startswith("<"),
                            (w, title))


class StrikeTest(Home):
    """R1, review 2's probe_r2e: a wish ending at the bound in a word, then struck."""

    def test_r1_a_request_struck_sends_no_prefix(self):
        wish = split_wish(ASKS)
        code, out, err = self.request(wants=wish)
        self.assertEqual(code, 0, err)
        code, out, err = self.issue("strike", "initech")
        self.assertEqual(code, 0, err)
        self.assertIn("Struck 1 word", out)
        code, screen, out = self.pty_send()
        self.assertEqual(code, 0, screen)
        title, body = self.sent()
        self.assertNotIn("initec", title + body)
        self.assertTrue(title.startswith(ASKS), title)
        self.assert_no_prefix(title, form.parse(self.draft(), PUBLIC["tools"])["wants"])

    def test_r1_a_problem_struck_sends_no_prefix(self):
        line = split_wish(TOOL + " ")
        code, out, err = self.problem(line)
        self.assertEqual(code, 0, err)
        code, out, err = self.issue("strike", "initech")
        self.assertEqual(code, 0, err)
        code, screen, out = self.pty_send()
        self.assertEqual(code, 0, screen)
        title, body = self.sent()
        self.assertNotIn("initec", title + body)
        self.assert_no_prefix(title, form.parse(self.draft(), PUBLIC["tools"])["happened"])

    def test_r1_a_request_cut_by_an_older_version_is_cut_again(self):
        wish = split_wish(ASKS)
        self.assertEqual(self.request(wants=wish)[0], 0)
        self.set_title(ASKS + old_cut(ASKS, wish))
        self.assertTrue(self.title().endswith(" initec"))
        self.assertEqual(self.issue("strike", "initech")[0], 0)
        fields = form.parse(self.draft(), PUBLIC["tools"])
        self.assertNotIn("initec", self.title())
        self.assertEqual(fields["title"], form._cut(form._asks(TOOL), fields["wants"]))

    def test_r1_a_problems_title_after_its_verb_is_cut_again(self):
        prefix = "%s show: " % TOOL
        line = split_wish(prefix)
        code, out, err = self.problem(line, "--ran", "agentik %s show" % TOOL, "--exit", "1")
        self.assertEqual(code, 0, err)
        self.set_title(prefix + old_cut(prefix, line))
        self.assertEqual(self.issue("strike", "initech")[0], 0)
        self.assertNotIn("initec", self.title())
        self.assertTrue(self.title().startswith(prefix), self.title())
        self.assertTrue(self.reads_back(self.draft()))

    def test_r1_one_long_word_is_cut_on_a_character_edge_and_again_once_struck(self):
        n = BOUND - len(ASKS) - len("initec")
        wish = "x" * n + "initech" + "z" * 40
        self.assertEqual(self.request(wants=wish)[0], 0)
        self.assertEqual(len(self.title().encode()), BOUND)  # R2: the one word, on a character's edge
        self.assertTrue(self.title().endswith("initec"))
        self.assertEqual(self.issue("strike", "initech")[0], 0)
        self.assertNotIn("initec", self.title())
        self.assertEqual(self.title(), ASKS + "x" * n)

    def test_r1_an_edit_of_wants_cuts_the_title_again(self):
        wish = split_wish(ASKS)
        self.assertEqual(self.request(wants=wish)[0], 0)
        self.set_title(ASKS + old_cut(ASKS, wish))
        code, screen, out = self.edit([("initech team", "globex team")])
        self.assertEqual(code, 0, screen)
        self.assertNotIn("initec", self.title())
        fields = form.parse(self.draft(), PUBLIC["tools"])
        self.assertIn("globex", fields["wants"])
        self.assertEqual(fields["title"], form._cut(form._asks(TOOL), fields["wants"]))

    def test_r1_a_title_written_by_hand_stays(self):
        wish = split_wish(ASKS)
        self.assertEqual(self.request(wants=wish)[0], 0)
        self.set_title(ASKS + "mute the meter line")
        self.assertEqual(self.issue("strike", "initech")[0], 0)
        self.assertEqual(self.title(), ASKS + "mute the meter line")


class CutTest(unittest.TestCase):
    """R2: the cut ends at the last whole word inside the bound."""

    def test_r2_a_request_title_ends_at_a_whole_word(self):
        wish = split_wish(ASKS)
        f = form.request(TOOL, wish, None, [], None)
        self.assertEqual(f["title"], wish[:len(wish) - len(" initech team")])
        self.assertLessEqual(len((ASKS + f["title"]).encode()), BOUND)

    def test_r2_a_problem_title_ends_at_a_whole_word(self):
        line = split_wish(TOOL + " ")
        self.assertEqual(form._cut(TOOL, line), line[:len(line) - len(" initech team")])

    def test_r2_one_word_over_the_bound_is_cut_on_a_character_edge(self):
        word = "é" * 80
        cut = form._cut(TOOL, "%s" % word)
        self.assertEqual(cut, "é" * ((BOUND - len(TOOL) - 1) // 2))
        self.assertEqual(form._cut(TOOL, "short words fit"), "short words fit")

    def test_r2_a_title_that_fits_is_not_moved(self):
        line = "a" * (BOUND - len(TOOL) - 1)
        self.assertEqual(form._cut(TOOL, line), line)
        self.assertEqual(form._cut(TOOL, line + " b"), line)


class EditTest(Home):
    """R3: an edit that types a title over the bound is cut to it, not refused."""

    def test_r3_a_long_title_typed_in_a_request_is_cut(self):
        self.assertEqual(self.request()[0], 0)
        typed = ASKS + "a title the person typed " + "word " * 20 + "end"
        code, screen, out = self.edit(first=typed)
        self.assertEqual(code, 0, screen)
        self.assertLessEqual(len(self.title().encode()), BOUND)
        self.assertTrue(typed.startswith(self.title()), self.title())
        self.assertTrue(self.title().endswith(" word"), self.title())
        self.assertTrue(self.reads_back(self.draft()))

    def test_r3_a_long_title_typed_in_a_problem_is_cut(self):
        self.assertEqual(self.problem("no profile for the team")[0], 0)
        typed = TOOL + " a title the person typed " + "word " * 20 + "end"
        code, screen, out = self.edit(first=typed)
        self.assertEqual(code, 0, screen)
        self.assertLessEqual(len(self.title().encode()), BOUND)
        self.assertTrue(typed.startswith(self.title()), self.title())
        self.assertTrue(self.reads_back(self.draft()))


class SendTest(Home):
    """R4: a draft struck under an older version, its marker the draft-time print, sent with no
    save between: the print sent and searched is the struck words'."""

    def stale(self, subject_of):
        data = self.draft()
        fields = form.parse(data, PUBLIC["tools"])
        unstruck = {k: (v.replace("<struck-1>", "acme") if isinstance(v, str) else v) for k, v in fields.items()}
        old = form.fingerprint(TOOL, subject_of(unstruck))
        self.put_draft(data.replace(fields["fingerprint"].encode(), old.encode()))
        self.assertEqual(send.marker(self.draft())[2], old)
        return old, form.fingerprint(TOOL, subject_of(fields))

    def check_sent(self, old, new):
        code, screen, out = self.pty_send()
        self.assertEqual(code, 0, screen)
        title, body = self.sent()
        self.assertEqual(send.marker(body.encode())[2], new)
        searched = " ".join(self.gh_calls("issue list")[0]["argv"])
        self.assertIn(new, searched)
        self.assertNotIn(old, searched + body)

    def test_r4_a_request_sends_the_print_of_its_words(self):
        self.assertEqual(self.request(wants="mute the meter for the acme team")[0], 0)
        self.assertEqual(self.issue("strike", "acme")[0], 0)
        old, new = self.stale(lambda f: form.wish(TOOL, f["wants"]))
        self.assertNotEqual(old, new)
        self.check_sent(old, new)

    def test_r4_a_problem_sends_the_print_of_its_words(self):
        self.assertEqual(self.problem("no profile for the acme team")[0], 0)
        self.assertEqual(self.issue("strike", "acme")[0], 0)
        old, new = self.stale(lambda f: form.subject(TOOL, f["ran"], f["exit"], f["rows"], {},
                                                     happened=f["happened"] or f["expected"] or ""))
        self.check_sent(old, new)


if __name__ == "__main__":
    unittest.main()
