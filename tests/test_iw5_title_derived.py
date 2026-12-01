"""Packet iw5-title-derived: a sent title is derived from its source, never patched.

R1: at `send`, and at every render shown before it, the title is computed from its source: a
request's Wants, a problem's Happened after the verb its subject gives, cut by iw4's whole-word
rule; the stored title is not read. R2: a title the person typed in an edit is kept only when
draft.json's `title_typed` says so, and is held to the list of struck words token by token; a draft
that kept no list has no typed title. R3: iw4-title-strike review 2's F1 to F3 as tests through
`send` (review 1's F1 and F2 are test_iw4_title_strike's ListTest).

The verb runs as rp6's tests run it: a temp HOME, a stub `gh` that records its argv and stdin, a
stub `ps` with no `claude` in it, and the typed word through `pty.fork`. Nothing here reaches the
network, runs the real `gh` or `claude`, or reads the real home. The names are made up.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_agentik_suite import LIB  # noqa: E402
from test_rp6_issue import PUBLIC, TOOL  # noqa: E402
from test_iw4_title_strike import ASKS, BOUND, Home, old_cut, split_wish  # noqa: E402

sys.path.insert(0, str(LIB))
from agentik_suite import form  # noqa: E402

LISTED = ("struck", "title_typed", "unlisted")  # what draft.json keeps that 0.7.60 did not


def twice(prefix, word, cutto, head=None):
    """A line in which `word` stands whole (in `head`, else at its start), then again where the
    bound after `prefix` splits it after `cutto`."""
    head = head or word + " wants mute "
    n = BOUND - len(prefix.encode()) - len(head) - 1 - len(cutto)
    assert n > 0
    return head + "y" * n + " " + word + " team"


class Derived(Home):

    def write_meta(self, meta):
        with open(os.path.join(self.draft_dir(), "draft.json"), "w") as fh:
            json.dump(meta, fh)

    def at_060(self, prefix, line, words):
        """The draft as 0.7.60 left it struck: each of `words` out of every field as its
        placeholder, the title as 0.7.60 cut it and then struck alike, so a word the cut split
        keeps its prefix; draft.json with no list, its title and fields the 0.7.60 save's."""
        data, title = self.draft(), old_cut(prefix, line)
        for n, w in enumerate(words, 1):
            data = data.replace(w.encode(), b"<struck-%d>" % n)
            title = title.replace(w, "<struck-%d>" % n)
        fields = form.parse(data, PUBLIC["tools"])
        fields["title"] = title
        self.put_draft(form.build(fields))
        meta = {k: v for k, v in self.meta().items() if k not in LISTED}
        self.write_meta(dict(meta, title=title, fields=fields))
        return title

    def send_clean(self, *gone):
        """The one issue sent; its title the derivation of the draft's source, with none of
        `gone` in it or the body."""
        code, screen, out = self.pty_send()
        self.assertEqual(code, 0, screen)
        title, body = self.sent()
        for word in gone:
            self.assertNotIn(word, title + body)
        fields = form.parse(self.draft(), PUBLIC["tools"])
        head = ASKS if fields.get("kind") == form.KIND else TOOL + " "
        self.assertEqual(title, head + form.derived(fields))
        return title

    def reword(self, text):
        path = os.path.join(self.home, "render.txt")
        with open(path, "w") as fh:
            fh.write(text)
        return self.issue("reword", path)


class Review2Test(Derived):
    """R3: iw4-title-strike review 2's three leak paths, each sent under the stub."""

    def test_f1_a_request_struck_whole_and_split_at_060_sends_no_prefix(self):
        line = twice(ASKS, "initechcorporation", "initechcorp")
        self.assertEqual(self.request(wants=line)[0], 0)
        title = self.at_060(ASKS, line, ["initechcorporation"])
        self.assertTrue(title.startswith("<struck-1> wants") and title.endswith(" initechcorp"), title)
        self.send_clean("initechcorp", "initec")

    def test_f1_a_problem_struck_whole_and_split_at_060_sends_no_prefix(self):
        line = twice(TOOL + " ", "initechcorporation", "initechcorp")
        self.assertEqual(self.problem(line)[0], 0)
        title = self.at_060(TOOL + " ", line, ["initechcorporation"])
        self.assertTrue(title.endswith(" initechcorp"), title)
        self.send_clean("initechcorp", "initec")

    def test_f1_two_words_struck_together_at_060_send_no_prefix(self):
        line = twice(ASKS, "initech", "initec", head="mute globexcorporation for ")
        self.assertEqual(self.request(wants=line)[0], 0)
        title = self.at_060(ASKS, line, ["globexcorporation", "initech"])
        self.assertTrue(title.startswith("mute <struck-1> for") and title.endswith(" initec"), title)
        self.assertEqual(self.issue("strike", "initech")[1].count("Struck 0 words"), 1)
        self.send_clean("initec", "globex")

    def test_f2_a_source_edited_at_060_sends_no_prefix(self):
        wish = split_wish(ASKS)
        self.assertEqual(self.request(wants=wish)[0], 0)
        self.at_060(ASKS, wish, ["initech"])
        data = self.draft()
        self.put_draft(data.replace(b"**Wants:** `mute the meter", b"**Wants:** `mute the metre"))
        self.assertIn(b"`mute the metre", self.draft())
        self.assertTrue(self.title().endswith("mute the meter for the " + "y" * 26 + " initec"), self.title())
        self.assertEqual(self.send_clean("initec"), ASKS + "mute the metre for the " + "y" * 26)

    def test_f3_a_reworded_request_struck_twice_sends_no_prefix(self):
        wish = "globexcorporation" + "x" * 33 + "initech" + "z" * 30
        self.assertEqual(self.request(wants=wish, why="the line repeats")[0], 0)
        code, out, err = self.reword("Wants: please %s\nWhy: the line repeats\n" % wish)
        self.assertEqual(code, 0, err)
        code, out, err = self.issue("strike", "globexcorporation", "initech")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.send_clean("initec", "globex"), ASKS + "please")


class SourceTest(Derived):
    """R1: the title shown and sent is the source's, whatever the file's title line holds."""

    def test_a_title_line_written_into_the_file_is_derived_everywhere(self):
        self.assertEqual(self.request(wants="mute the meter for the initech team")[0], 0)
        self.set_title(ASKS + "hush initec")
        code, out, err = self.issue("show")
        self.assertEqual(code, 0, err)
        self.assertIn(ASKS + "mute the meter for the initech team", out)
        self.assertNotIn("hush", out)
        self.assertEqual(self.send_clean("hush"), ASKS + "mute the meter for the initech team")

    def test_the_list_shows_the_derived_title_of_a_060_draft(self):
        wish = split_wish(ASKS)
        self.assertEqual(self.request(wants=wish)[0], 0)
        self.at_060(ASKS, wish, ["initech"])
        code, out, err = self.issue()
        self.assertEqual(code, 0, err)
        self.assertNotIn("initec", out)
        self.assertIn("mute the meter for the " + "y" * 26, out)

    def test_a_problems_title_keeps_its_verb(self):
        line = split_wish("%s show: " % TOOL)
        self.assertEqual(self.problem(line, "--ran", "agentik %s show" % TOOL, "--exit", "1")[0], 0)
        made = self.title()
        self.assertTrue(made.startswith("%s show: mute" % TOOL), made)
        self.set_title("%s show: other words" % TOOL)
        self.assertEqual(self.send_clean(), made)


class TypedTest(Derived):
    """R2: a title the person typed, kept under its marker and held to the struck words."""

    def test_a_typed_title_is_kept_and_sent(self):
        self.assertEqual(self.request(wants="mute the meter for the initech team")[0], 0)
        code, screen, out = self.edit(first=ASKS + "hush the meter line")
        self.assertEqual(code, 0, screen)
        self.assertTrue(self.meta()["title_typed"])
        self.assertEqual(self.title(), ASKS + "hush the meter line")
        code, screen, out = self.pty_send()
        self.assertEqual(code, 0, screen)
        self.assertEqual(self.sent()[0], ASKS + "hush the meter line")

    def test_a_typed_title_is_held_to_the_list_token_by_token(self):
        self.assertEqual(self.request(wants="mute the meter for the initech team")[0], 0)
        self.assertEqual(self.issue("strike", "initech")[0], 0)
        code, screen, out = self.edit(first=ASKS + "hush INITECH, initechcorp and its globex Inité in")
        self.assertEqual(code, 0, screen)
        want = ASKS + "hush <struck-1>, <struck-1> and its globex <struck-1> <struck-1>"
        self.assertEqual(self.title(), want)  # `in`, a prefix of the struck word: the cost
        code, screen, out = self.pty_send()
        self.assertEqual(code, 0, screen)
        self.assertEqual(self.sent()[0], want)

    def test_a_title_set_back_to_its_source_loses_the_mark_and_follows(self):
        self.assertEqual(self.request(wants="mute the meter for the acme team")[0], 0)
        self.assertEqual(self.edit(first=ASKS + "hush the meter")[0], 0)
        self.assertTrue(self.meta().get("title_typed"))
        self.assertEqual(self.edit(first=ASKS + "mute the meter for the acme team")[0], 0)
        self.assertFalse(self.meta().get("title_typed"))
        self.assertEqual(self.edit([("acme team", "globex team")])[0], 0)
        self.assertEqual(self.title(), ASKS + "mute the meter for the globex team")

    def test_a_draft_that_kept_no_list_has_no_typed_title(self):
        self.assertEqual(self.request(wants="mute the meter for the acme team")[0], 0)
        self.write_meta({k: v for k, v in self.meta().items() if k not in LISTED})
        for _ in range(2):
            self.assertEqual(self.edit(first=ASKS + "hush the meter")[0], 0)
            self.assertEqual(self.title(), ASKS + "mute the meter for the acme team")
            self.assertTrue(self.meta()["unlisted"])
        self.send_clean("hush")


class UnitTest(unittest.TestCase):
    """form.derived and form.typed."""

    def test_typed_folds_case_and_accents_and_leaves_placeholders(self):
        pairs = [["ünitéch", "<struck-1>"], ["acme", "<struck-2>"]]
        self.assertEqual(form.typed("UNITE <struck-1> acmes ACM ok", pairs),
                         "<struck-1> <struck-1> <struck-2> <struck-2> ok")
        self.assertEqual(form.typed("hush initec", []), "hush initec")

    def test_derived_reads_the_source_alone(self):
        f = form.request(TOOL, "mute the meter", None, [], None) | {"title": "other"}
        self.assertEqual(form.derived(f), "mute the meter")
        self.assertEqual(form.titled(f)["title"], "mute the meter")
        self.assertEqual(form.titled(f, [], True)["title"], "other")
        self.assertEqual(form.titled(f, None, True)["title"], "mute the meter")


if __name__ == "__main__":
    unittest.main()
