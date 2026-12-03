"""Packet ux5-status-rows: `status` leads with the rows in flight and hides the parts nobody set up.

R1, amended by review 1's ruling: the rows part orders live rows by the states the rows read gives,
the one furthest from done first (building, to fix, built, reviewed, ready, then any other state not
pushed, in the read's order) and folds pushed rows into one count line. R2: a part with nothing declared (no
watchers, no hq among the checkouts) prints no line unless `--all`; a watcher declared but not
checked still draws its part (review 1 F1). R3: the README's count of parts
is what `status --all` prints, and its no-clone install sentence names `agentik setup`.

The homes are su6's RowsHome and su2's ReadHome, under temp folders; made-up names only.
"""
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_agentik_suite import LIB  # noqa: E402
from test_su1_status_check import NOW  # noqa: E402
from test_su2_read import ReadHome  # noqa: E402
from test_su6_rows_part import ROWS, RowsHome, fix  # noqa: E402
from agentik_suite import status_screen  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORDS = {"three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}


def part_lines(lines, label):
    """The lines of the part whose label is `label`: its first and each under it."""
    found, inside = [], False
    for line in lines:
        if line[6:].startswith(label + " "):
            inside = True
        elif line[:16].strip():
            inside = False
        if inside:
            found.append(line)
    return found


def labels(lines):
    """The labels drawn, in order: each line's word after the mark's column, where it has one."""
    return [line[6:16].strip() for line in lines if line[6:16].strip()]


class FoldTest(RowsHome):
    """R1: 4 pushed and 3 live rows draw the 3 live first, by state, then one count line."""

    def test_r1_live_rows_first_pushed_folded(self):
        obj = fix("rows.json")
        base = obj["rows"][1]
        pushed = [dict(base, row="kb%d-old" % i, state="pushed", owed=1 if i < 2 else 0) for i in range(4)]
        live = [dict(base, row="kb7-reed", state="built"), dict(base, row="kb8-moth", state="briefed"),
                dict(base, row="kb9-wren", state="reviewed")]
        obj["rows"] = pushed[:2] + [live[0]] + pushed[2:] + live[1:]
        self.rows_answer(obj)
        part = part_lines(self.screen(), "rows")
        self.assertEqual(len(part), 4, part)
        self.assertIn("kb7-reed", part[0])  # built before reviewed (R1, amended)
        self.assertIn("kb9-wren", part[1])
        self.assertIn("kb8-moth", part[2])
        self.assertFalse([l for l in part if "-old" in l], part)
        self.assertIn("4 landed, 2 with owed steps: agentik %s rows" % ROWS, part[3])  # the rows read's tool
        self.assertNotIn("more", part[3])

    def order(self, states):
        """The states of the rows part's lines, for one row a state given in `states`' order."""
        obj = fix("rows.json")
        base = obj["rows"][1]
        obj["rows"] = [dict(base, row="kc%d-%s" % (i, s.replace(" ", "-")), state=s) for i, s in enumerate(states)]
        self.rows_answer(obj)
        part = part_lines(self.screen(), "rows")
        return [next(s for s in states if "-" + s.replace(" ", "-") + " " in l + " ") for l in part]

    def test_r1_order_of_states(self):
        """The rows read's own states (its rows.py, word and judged), furthest from
        done first; the cap of five rows splits them over two screens."""
        self.assertEqual(self.order(("ready", "reviewed", "to fix", "built", "building")),
                         ["building", "to fix", "built", "reviewed", "ready"])
        self.assertEqual(self.order(("landed", "waits", "ready", "to rule", "briefed")),
                         ["ready", "landed", "waits", "to rule", "briefed"])


class FreshTest(ReadHome):
    """R2: a repo with no watchers declared and no hq draws neither part, but under `--all`."""

    def setUp(self):
        ReadHome.setUp(self)
        self.write(self.user, "")

    def screen(self, *more):
        p = subprocess.run([str(LIB.parent / "bin" / "agentik-suite"), "status", "--now", NOW, "--ps", self.ps]
                           + list(more), capture_output=True, text=True, env=self.env(TZ="UTC"), timeout=60,
                           cwd=self.repo)
        self.assertNotIn("Traceback", p.stdout + p.stderr)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout.splitlines()

    def test_r2_fresh_repo_hides_watchers_and_rows(self):
        lines = self.screen()
        self.assertFalse(part_lines(lines, "watchers"), lines)
        self.assertFalse(part_lines(lines, "rows"), lines)
        self.assertTrue(part_lines(lines, "gate"), lines)

    def test_r2_all_draws_both(self):
        lines = self.screen("--all")
        self.assertIn("none declared", " ".join(part_lines(lines, "watchers")), lines)
        self.assertIn("no hq", " ".join(part_lines(lines, "rows")), lines)

    def test_f1_unchecked_watcher_draws_its_part(self):
        """Review 1 F1: a watcher declared with no `start` is declared, so its part is drawn."""
        self.write(self.user, "watchers:\n  nightly:\n    match: acme-watch\n")
        lines = self.screen()
        self.assertTrue(part_lines(lines, "watchers"), lines)

    def test_r2_all_draws_every_part(self):
        """R3's count: the parts `--all` draws are status_screen.PARTS, in order."""
        drawn = [w for w in labels(self.screen("--all")) if w in status_screen.PARTS]
        self.assertEqual(tuple(drawn), status_screen.PARTS)


class ReadmeTest(unittest.TestCase):
    """R3: the README's status row counts the parts `--all` prints; the no-clone sentence names setup."""

    def setUp(self):
        with open(os.path.join(ROOT, "README.md")) as fh:
            self.text = fh.read()

    def test_r3_parts_counted(self):
        row = next(l for l in self.text.splitlines() if l.startswith("| `agentik-suite status"))
        said = re.search(r"one screen of (\w+) parts", row)
        self.assertIsNotNone(said, row)
        self.assertEqual(WORDS.get(said.group(1)), len(status_screen.PARTS), row)
        self.assertIn("--all", row)

    def test_r3_no_clone_install_names_setup(self):
        line = next(l for l in self.text.splitlines() if "no clone" in l)
        self.assertIn("agentik setup", line)
        self.assertNotIn("a person's install is the clone", self.text)
        self.assertIn("contributor", line)


if __name__ == "__main__":
    unittest.main()
