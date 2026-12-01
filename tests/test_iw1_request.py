"""Packet iw1-request: a request through `agentik issue new --request`, its own fingerprint, and
the skill's warning first (hq design/40 section 2 items 2 and 3, section 7 R2-F1 and R2-F2).

The verb runs as rp6's tests run it: a temp HOME, a stub `gh` that records its argv and stdin, a
stub `ps` with no `claude` in it, and the typed word through `pty.fork`. Nothing here reaches the
network, runs the real `gh` or `claude`, or reads the real home. The scrub's corpus is rp2's,
assembled at run time with its made-up marker.
"""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_agentik_suite import LIB, PLUGIN, ROOT  # noqa: E402
from test_rp6_issue import NAMES, PUBLIC, TOOL, URL, IssueHome, system_line  # noqa: E402
import test_rp2_scrub as rp2  # noqa: E402
from test_rp4_form import ALPHA, FAILING  # noqa: E402

sys.path.insert(0, str(LIB))
from agentik_suite import form, issue, issues, send  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "iw1-request.md"
SKILL = PLUGIN / "skills" / "issue" / "SKILL.md"
WANTS = "a way to mute the meter line for one sitting at a time"
WHY = "the line repeats every turn and pushes the work off the screen in billing-api"
RENDER = ("Wants: %s, from the command line\n"
          "Why: the line repeats every turn and pushes the work off the screen in <struck-1>, so it "
          "gets in the way\n" % WANTS)
VERSIONS = [{"name": "suite", "plugin": "0.6.0", "commit": None, "launcher": None},
            {"name": "door", "plugin": None, "commit": None, "launcher": None},
            {"name": "widget", "plugin": "1.2.3", "commit": None, "launcher": None}]
SYSTEM = {"os": "Darwin", "release": "25.0.0", "arch": "arm64", "python": "3.12.1",
          "claude": "2.1.0", "where": "at a terminal"}
LOGGED = r'''#!/bin/sh
echo "$@" >> %s
[ "$1" = doctor ] && { echo '{"schema": "agentik.doctor/1", "ok": true, "checks": []}'; exit 0; }
exit 0
'''


class RequestHome(IssueHome):
    def request(self, *more, tool=TOOL, wants=WANTS, why=WHY, **env):
        args = ["new"] + ([tool] if tool else []) + ["--request"]
        args += (["--wants", wants] if wants is not None else []) + (["--why", why] if why is not None else [])
        return self.issue(*args, *more, **env)

    def meta(self):
        with open(os.path.join(self.draft_dir(), "draft.json")) as fh:
            return json.load(fh)

    def drafts_made(self):
        return sorted(os.listdir(self.drafts)) if os.path.isdir(self.drafts) else []


class GoldenTest(RequestHome):
    """R6: a request drafted, struck, reworded and sent under the stubs; its bytes the golden file's."""

    def golden(self):
        text = FIXTURE.read_text().replace("{system}", system_line())
        for n, name in enumerate(NAMES):
            text = text.replace("{tool-%d}" % n, name)
        return text.encode()

    def test_1_drafted_struck_reworded_and_sent(self):
        code, out, err = self.request()
        self.assertEqual(code, 0, err)
        data = self.draft()
        self.assertIn(data.decode(), out)
        self.assertTrue(data.startswith(("%s request: %s\n\n**Wants:** " % (TOOL, WANTS)).encode()), data)
        self.assertIn("public", out)  # new's warning, whole, after the draft
        code, out, err = self.issue("strike", "billing-api")
        self.assertEqual(code, 0, err)
        self.assertIn("Struck 1 word in 1 place: <struck-1>.", out)
        path = os.path.join(self.home, "render.txt")
        with open(path, "w") as fh:
            fh.write(RENDER)
        code, out, err = self.issue("reword", path)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.draft(), self.golden())
        code, screen, out = self.pty_send()
        self.assertEqual(code, 0, screen)
        searched = self.gh_calls("issue list")
        self.assertEqual(len(searched), 1)
        # the print of the Wants as sent, the reworded one (review 1 F2), in the marker and the search
        sent = form.parse(self.golden(), PUBLIC["tools"])
        self.assertEqual(sent["fingerprint"], form.fingerprint(TOOL, form.wish(TOOL, sent["wants"])))
        self.assertIn("%s in:body" % sent["fingerprint"], searched[0]["argv"])
        made = self.gh_calls("issue create")
        self.assertEqual(len(made), 1)
        argv = made[0]["argv"]
        title = argv[argv.index("-t") + 1]
        self.assertEqual((title + "\n\n" + made[0]["stdin"]).encode(), self.golden())
        self.assertEqual(out, URL + "\n")

    def test_2_reads_back_and_the_maintainer_reads_a_request(self):
        self.request()
        data = self.draft()
        fields = form.parse(data, PUBLIC["tools"])
        self.assertEqual(fields["kind"], "request")
        self.assertEqual((fields["wants"], fields["why"]), (WANTS, WHY))
        self.assertEqual(form.build(fields), data)
        self.assertEqual(send.marker(data)[0], TOOL)
        title, body = data.decode().split("\n\n", 1)
        self.assertEqual(issues.kind(body, title), "request")
        self.assertLess(len(data), 2048)

    def test_3_no_doctor_no_checks_no_output(self):
        log = os.path.join(self.home, "tool-calls.txt")
        self.stub("agentik-" + TOOL, LOGGED % log)
        code, out, err = self.request()
        self.assertEqual(code, 0, err)
        data = self.draft()
        for word in (b"**Ran:**", b"**Happened:**", b"<details>", b"Plugins: ", b"Last lines:"):
            self.assertNotIn(word, data)
        calls = open(log).read() if os.path.exists(log) else ""
        self.assertNotIn("doctor", calls)

    def test_4_the_tool_named_else_the_suite(self):
        code, out, err = self.request(tool=None)
        self.assertEqual(code, 0, err)
        self.assertTrue(self.draft().startswith(b"suite request: "), self.draft())
        self.assertEqual(self.meta()["repo"], PUBLIC["tools"]["suite"])


class UsageTest(RequestHome):
    def test_5_a_problem_flag_with_request_is_exit_2(self):
        with open(os.path.join(self.work, "out.txt"), "w") as fh:
            fh.write("x\n")
        for more in (["--ran", "agentik %s doctor" % TOOL], ["--exit", "2"], ["--output", "out.txt"],
                     ["--expected", "quiet"]):
            code, out, err = self.request(*more)
            self.assertEqual(code, 2, (more, err))
            self.assertIn(more[0], err)
        for more in (["--wants", WANTS], ["--why", WHY]):
            code, out, err = self.issue("new", TOOL, *more)
            self.assertEqual(code, 2, (more, err))
        code, out, err = self.request(wants=None)  # no terminal to ask on
        self.assertEqual(code, 2, err)
        self.assertIn("--wants", err)
        self.assertEqual(self.drafts_made(), [])

    def test_6_drop_words_and_system_and_no_other(self):
        self.request()
        code, out, err = self.issue("drop", "words")
        self.assertEqual(code, 0, err)
        data = self.draft()
        self.assertNotIn(b"**Why:**", data)
        code, out, err = self.issue("drop", "system")
        self.assertEqual(code, 0, err)
        data = self.draft()
        self.assertNotIn(b"Claude Code", data)
        self.assertTrue(self.reads_back(data))
        for section in ("checks", "plugins", "output"):
            code, out, err = self.issue("drop", section)
            self.assertEqual(code, 2, err)
            self.assertIn("system", err)
            self.assertIn("words", err)
            self.assertEqual(self.draft(), data)

    def test_7_reword_takes_wants_and_why(self):
        self.request()
        before = self.draft()
        path = os.path.join(self.home, "render.txt")
        with open(path, "w") as fh:
            fh.write("Happened: %s\nExpected: %s\n" % (WANTS, WHY))
        code, out, err = self.issue("reword", path)
        self.assertEqual(code, 2, err)
        self.assertIn("Wants", err)
        with open(path, "w") as fh:
            fh.write("Wants: %s for Zorblat\nWhy: %s\n" % (WANTS, WHY))
        code, out, err = self.issue("reword", path)
        self.assertEqual(code, 1, err)
        self.assertEqual(self.draft(), before)


class ScrubTest(unittest.TestCase):
    """R6: rp2's corpus through Wants and Why; every marker gone."""

    def hostile(self):
        lines = [raw for raw, _ in rp2.PATHS + rp2.TAILS + rp2.NAMES] + rp2.secret_lines()
        return lines + ["at %s ok" % p for p in rp2.UNKEPT] + ["\n".join(rp2.key_block())]

    def test_8_the_corpus_through_wants_and_why(self):
        m = rp2.machine()
        tools = {"widget": "acmeorg/agentik-widget", "suite": "acmeorg/agentik-commons"}
        for raw in self.hostile():
            for at, (wants, why) in zip(("wants", "why", "both"),
                                        ((raw, "plain words"), ("plain words", raw), (raw, raw))):
                with self.subTest(raw=raw[:16], at=at):
                    fields, _layer = issue.request_fields(m, "widget", wants, why, VERSIONS, SYSTEM)
                    data = form.build(fields)
                    self.assertNotIn(rp2.MARK, data.decode().lower())
                    self.assertEqual(form.parse(data, tools), fields)
                    self.assertEqual(send.check(data, m, {"tools": tools}, form, issue.scrub), [])


class FingerprintTest(RequestHome):
    """R6, R2-F1: a request's subject is its wish; a problem with no command and no row its Happened."""

    def test_9_two_wishes_two_fingerprints_and_one_wish_one(self):
        a = form.wish("widget", "A way to mute the meter, please!")
        self.assertEqual(a, "want:widget:a way to mute the meter please")
        self.assertEqual(a, form.wish("widget", "a  way to mute: the METER please"))
        self.assertNotEqual(a, form.wish("widget", "a way to colour the meter"))
        self.assertNotEqual(a, form.wish("gadget", "a way to mute the meter please"))
        prints = []
        for wants in (WANTS, "a second wish for the same tool", WANTS.upper()):
            code, out, err = self.request(wants=wants)
            self.assertEqual(code, 0, err)
            prints.append(self.meta()["fingerprint"])
        self.assertNotEqual(prints[0], prints[1])
        self.assertEqual(prints[0], prints[2])

    def test_10_a_match_refuses_and_not_a_duplicate_passes(self):
        self.request()
        self.gh_answer("issue_list", json.dumps([{"number": 7, "state": "OPEN", "title": "x",
                                                  "url": URL}]))
        code, out, err = self.issue("send", "--dry-run")
        self.assertEqual(code, 1, err)
        self.assertIn(URL, err)
        code, out, err = self.issue("send", "--dry-run", "--not-a-duplicate")
        self.assertEqual(code, 2, err)  # past the search: no terminal to show it on
        self.assertNotIn(URL, err)

    def test_11_the_no_command_problem_pair(self):
        one = form.subject("alpha", None, None, [], ALPHA, happened="resolve: no profile found")
        two = form.subject("alpha", None, None, [], ALPHA, happened="the meter stays at zero")
        self.assertEqual(one, "happened:alpha:resolve no profile found")
        self.assertNotEqual(form.fingerprint("alpha", one), form.fingerprint("alpha", two))
        self.assertEqual(one, form.subject("alpha", None, None, [["beta", "fail", "x", "y"]], ALPHA,
                                           happened="Resolve: no profile found."))
        self.assertEqual(form.subject("alpha", None, None, [], ALPHA), "check:alpha::")
        # every other problem's subject is the rp tests' own, whatever its Happened says
        row = ["alpha", "fail", "doctor", FAILING]
        for args, want in (((None, None, [row]), "check:alpha:doctor:doctor failing resolved meter"),
                           (("agentik alpha doctor --json", 2, []), "ran:alpha:doctor:2"),
                           (("make check", 1, [row]), "ran:other:1")):
            self.assertEqual(form.subject("alpha", *args, ALPHA), want)
            self.assertEqual(form.subject("alpha", *args, ALPHA, happened="anything at all"), want)

    def test_12_the_verb_hashes_happened_when_no_row_names_the_tool(self):
        self.stub("agentik-" + TOOL, LOGGED % os.path.join(self.home, "calls.txt"))
        prints = []
        for n, last in enumerate(("resolve: no profile found", "the meter stays at zero",
                                  "Resolve: no profile found.")):
            name = "out-%d.txt" % n
            with open(os.path.join(self.work, name), "w") as fh:
                fh.write(last + "\n")
            code, out, err = self.issue("new", TOOL, "--output", name)
            self.assertEqual(code, 0, err)
            prints.append(self.meta()["fingerprint"])
        self.assertNotEqual(prints[0], prints[1])
        self.assertEqual(prints[0], prints[2])
        self.assertEqual(prints[0], form.fingerprint(TOOL, "happened:%s:resolve no profile found" % TOOL))


class FormTest(unittest.TestCase):
    """R2: the title the form's reader reads, a space after the tool (R2-F2); 72 bytes."""

    def test_13_a_long_wish_is_cut_and_reads_back(self):
        f = form.request("widget", "word " * 60, None, VERSIONS, SYSTEM)
        data = form.build(f)
        title = data.decode().split("\n", 1)[0]
        self.assertTrue(title.startswith("widget request: "))
        self.assertLessEqual(len(title.encode()), form.TITLE_BYTES)
        self.assertEqual(form.parse(data, {"widget": "x", "suite": "y"}), f)
        self.assertNotIn(b"**Why:**", data)
        self.assertTrue(data.endswith(b" request\n"))

    def test_14_a_problem_marker_on_a_request_is_not_the_form(self):
        data = form.build(form.request("widget", "a wish", "a reason", VERSIONS, SYSTEM))
        tools = {"widget": "x", "suite": "y"}
        for bad in (data.replace(b" request\n", b"\n"), data.replace(b"widget request: ", b"widget ask: ")):
            with self.assertRaises(form.NotTheForm):
                form.parse(bad, tools)


class SkillTest(unittest.TestCase):
    """R5: the warning first, whole; the user's own words only; a request's branch."""

    def test_15_the_warning_opens_the_skill(self):
        text = SKILL.read_text()
        body = text.split("---", 2)[2]
        warning = body.index("public and permanent")
        self.assertLess(warning, body.index("\n1. "))
        para = [p for p in body.split("\n\n") if "public and permanent" in p][0]
        for word in ("people", "clients", "employers", "machines", "paths", "addresses", "hostnames",
                     "repo names", "logs", "secrets", "in confidence", "scrub", "send"):
            self.assertIn(word, para)
        self.assertIn("whole", body[:warning + len(para) + 200])
        for word in ("conversation", "transcript", "record", "found"):
            self.assertIn(word, body[:body.index("\n1. ")])
        self.assertRegex(body, r"agentik issue new TOOL --request --wants '[^']+' --why '[^']+'")
        self.assertEqual(text.count("agentik issue send"), 1)
        self.assertTrue(re.search(r"\n4\. .*agentik issue send", body))


PASSING = r'''#!/usr/bin/python3 -I
import json, sys
if sys.argv[1:2] == ["doctor"]:
    print(json.dumps({"schema": "agentik.doctor/1", "ok": True, "checks": [
        {"name": "doctor", "status": "pass", "detail": "all fine here", "remedy": None}]}))
sys.exit(0)
'''
GUESSES = ("acme", "Acme", "ACME", "globex", "initech", "team", "client", "billing")


class ReviewOneTest(RequestHome):
    """Review 1's four findings, each its repro: F1 a strike in a title, F2 the struck word in the
    fingerprint, F3 a no-command pair whose Happened is filled late, F4 a tool's passing rows."""

    def marker(self):
        return send.marker(self.draft())[2]

    def fields(self):
        return form.parse(self.draft(), PUBLIC["tools"])

    def title(self):
        return self.draft().split(b"\n", 1)[0]

    def problem(self, line, *more, doctor=None):
        self.stub("agentik-" + TOOL, doctor or LOGGED % os.path.join(self.home, "calls.txt"))
        name = "out-%d.txt" % len(self.drafts_made())
        with open(os.path.join(self.work, name), "w") as fh:
            fh.write(line + "\n")
        return self.issue("new", TOOL, "--output", name, *more)

    def assert_recovers_nothing(self, subject_of):
        """The marker is the hash of the sent fields' own words, and no guess at the struck word
        gives it back."""
        fields = self.fields()
        self.assertEqual(self.marker(), form.fingerprint(TOOL, subject_of(fields)))
        self.assertEqual(self.marker(), self.meta()["fingerprint"])
        for guess in GUESSES:
            fake = {k: (v.replace("<struck-1>", guess) if isinstance(v, str) else v) for k, v in fields.items()}
            self.assertNotEqual(self.marker(), form.fingerprint(TOOL, subject_of(fake)), guess)

    def test_f1_a_strike_in_a_requests_title_recuts_it(self):
        for word in ("mute", "meter", "sitting"):
            code, out, err = self.request()
            self.assertEqual(code, 0, err)
            self.assertGreater(len(self.title()), 66)
            code, out, err = self.issue("strike", word)
            self.assertEqual(code, 0, err)
            self.assertNotIn("Traceback", err)
            data = self.draft()
            self.assertNotIn(word.encode(), data)
            self.assertLessEqual(len(self.title()), form.TITLE_BYTES)
            self.assertTrue(self.title().startswith(("%s request: " % TOOL).encode()), self.title())
            self.assertTrue(self.reads_back(data))

    def test_f1_a_strike_in_a_problems_title_of_71_bytes(self):
        line = "acme " + "x" * (71 - len(TOOL) - 1 - 5)
        code, out, err = self.problem(line)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(self.title()), 71)
        code, out, err = self.issue("strike", "acme")
        self.assertEqual(code, 0, err)
        self.assertNotIn(b"acme", self.draft())
        self.assertLessEqual(len(self.title()), form.TITLE_BYTES)
        self.assertTrue(self.title().startswith(("%s <struck-1>" % TOOL).encode()), self.title())

    def test_f2_a_struck_word_of_a_request_is_not_in_its_fingerprint(self):
        code, out, err = self.request(wants="mute the meter for the acme team")
        self.assertEqual(code, 0, err)
        code, out, err = self.issue("strike", "acme")
        self.assertEqual(code, 0, err)
        code, screen, out = self.pty_send()
        self.assertEqual(code, 0, screen)
        made = self.gh_calls("issue create")[0]
        sent = made["stdin"].encode()
        self.assertNotIn(b"acme", sent)
        self.assertIn(b"for the <struck-1> team", sent)
        searched = self.gh_calls("issue list")[0]["argv"]
        self.assertIn("%s in:body" % send.marker(sent)[2], searched)
        self.assertEqual(send.marker(sent)[2], self.marker())
        self.assert_recovers_nothing(lambda f: form.wish(TOOL, f["wants"]))

    def test_f2_a_struck_word_of_a_problems_happened_is_not_in_its_fingerprint(self):
        code, out, err = self.problem("no profile for the acme team")
        self.assertEqual(code, 0, err)
        code, out, err = self.issue("strike", "acme")
        self.assertEqual(code, 0, err)
        self.assertNotIn(b"acme", self.draft())
        self.assertEqual(self.marker(), form.fingerprint(TOOL, "happened:%s:no profile for the struck 1 team" % TOOL))
        self.assert_recovers_nothing(lambda f: form.subject(TOOL, f["ran"], f["exit"], f["rows"], {},
                                                            happened=f["happened"]))

    def test_f3_a_no_command_pair_whose_happened_is_empty_or_filled_late(self):
        self.stub("agentik-" + TOOL, LOGGED % os.path.join(self.home, "calls.txt"))
        prints = []
        for expected in ("the meter should show", "a profile should resolve"):
            code, out, err = self.issue("new", TOOL, "--expected", expected)
            self.assertEqual(code, 0, err)
            self.assertIn(b"**Happened:** (empty)", self.draft())
            prints.append(self.marker())
            self.assertEqual(prints[-1], form.fingerprint(TOOL, "happened:%s:%s" % (TOOL, expected)))
        self.assertNotEqual(prints[0], prints[1])
        self.assertNotEqual(prints[0], "ed4746eb0bae")
        late = []
        for happened in ("the meter stays blank", "no profile resolves at all"):
            code, out, err = self.issue("new", TOOL, "--expected", "the meter should show")
            self.assertEqual(code, 0, err)
            path = os.path.join(self.home, "render-%d.txt" % len(late))
            with open(path, "w") as fh:
                fh.write("Happened: %s\nExpected: the meter should show\n" % happened)
            code, out, err = self.issue("reword", path)
            self.assertEqual(code, 0, err + out)
            late.append(self.marker())
            self.assertEqual(late[-1], form.fingerprint(TOOL, "happened:%s:%s" % (TOOL, happened)))
            self.assertEqual(late[-1], self.meta()["fingerprint"])
        self.assertNotEqual(late[0], late[1])

    def test_f4_passing_rows_of_the_tool_take_the_happened_branch(self):
        row = ["alpha", "pass", "doctor", "all fine here"]
        one = form.subject("alpha", None, None, [row], ALPHA, happened="first wish")
        two = form.subject("alpha", None, None, [row], ALPHA, happened="other thing")
        self.assertEqual((one, two), ("happened:alpha:first wish", "happened:alpha:other thing"))
        warn = ["alpha", "warn", "doctor", "a warning here"]
        self.assertEqual(form.subject("alpha", None, None, [warn, row], ALPHA, happened="x y"), "happened:alpha:x y")
        self.assertEqual(form.subject("alpha", None, None, [row], ALPHA), "check:alpha:doctor:all fine here")
        failing = ["alpha", "fail", "doctor", FAILING]
        self.assertEqual(form.subject("alpha", None, None, [row, failing], ALPHA, happened="x"),
                         "check:alpha:doctor:doctor failing resolved meter")
        prints = []
        for line in ("the meter stays blank", "no profile resolves at all"):
            code, out, err = self.problem(line, doctor=PASSING)
            self.assertEqual(code, 0, err)
            mine = [row for row in self.fields()["rows"] if row[0] == TOOL]
            self.assertTrue(mine)  # the tool has rows, and none of them fails
            self.assertEqual([row for row in mine if row[1] == "fail"], [])
            prints.append(self.marker())
        self.assertNotEqual(prints[0], prints[1])
        self.assertEqual(prints[0], form.fingerprint(TOOL, "happened:%s:the meter stays blank" % TOOL))


if __name__ == "__main__":
    unittest.main()
