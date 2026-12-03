"""The `agentik` marketplace (agentik-r1 5.2): the committed file passes
scripts/marketplace-check, each broken shape exits 1, usage exits 2, and
`make local-marketplace` writes the same entries with file:// urls into a
scratch folder, less the `suite` entry, plus an overlay's further entries, which
`--local` holds to the five's shape. The published file holds the five tools and
suite (hq design/04 section 5), suite on commons' own url and `plugins/suite`.
No entry holds a `version`: plugin.json is the one pin (packet m1, M1 to M7).
Every overlay is the test's own; nothing reads the network. Under `--local`
each entry's checkout holds a plugin.json whose description is the entry's,
and the plain check holds this repo's own plugins to theirs (packet
ux15-plugin-descs R1, R2): each fixture checkout is planted under the temp dir."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "scripts" / "marketplace-check"
LOCAL = ROOT / "scripts" / "local-marketplace"
FILE = ROOT / ".claude-plugin" / "marketplace.json"
TOOLS = ["agents", "decisions", "relay", "respeak", "session"]
SIX = sorted(TOOLS + ["suite"])
VERSION_SET = "version is set; plugin.json holds the one version"
# the removed script and target, split so the packet's grep finds no line here
GONE, GONE_TARGET = "marketplace" "-versions", "make" " versions"
SUITE_SOURCE = {"source": "git-subdir", "path": "plugins/suite",
                "url": "https://github.com/agentik-dev/agentik-commons.git"}
EXTRA = {"name": "extra", "description": "A made-up plugin.",
         "source": {"source": "git-subdir", "path": "plugin",
                    "url": "https://github.com/agentik-dev/agentik-extra.git"}}


def plant(code, name, description, path="plugin"):
    """A checkout of agentik-<name> under code whose plugin.json holds description;
    None leaves the key out."""
    folder = Path(code, "agentik-" + name, path, ".claude-plugin")
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {"name": name, "version": "0.1.0"}
    if description is not None:
        manifest["description"] = description
    (folder / "plugin.json").write_text(json.dumps(manifest))
    return folder / "plugin.json"


def plant_all(code, plugins):
    """A matching checkout for every entry but suite."""
    for p in plugins:
        if isinstance(p, dict) and isinstance(p.get("name"), str) and p["name"] != "suite":
            plant(code, p["name"], p.get("description"))


def check(*args, cwd=ROOT):
    p = subprocess.run([str(CHECK), *args], capture_output=True, text=True, cwd=cwd)
    return p.returncode, p.stdout, p.stderr


class MarketplaceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = json.loads(FILE.read_text())
        self.code = os.path.join(self.tmp.name, "code dir")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, data, name="m.json"):
        path = os.path.join(self.tmp.name, name)
        Path(path).write_text(data if isinstance(data, str) else json.dumps(data))
        return path

    def test_committed_file_is_valid(self):
        code, out, err = check()
        self.assertEqual((code, err), (0, ""))
        self.assertIn("valid", out)
        self.assertEqual(self.data["name"], "agentik")
        self.assertEqual(sorted(p["name"] for p in self.data["plugins"]), SIX)
        self.assertEqual(self.data["plugins"][-1]["name"], "suite")  # after the five
        for p in self.data["plugins"]:
            self.assertEqual(p["source"], SUITE_SOURCE if p["name"] == "suite" else {
                "source": "git-subdir", "path": "plugin",
                "url": "https://github.com/agentik-dev/agentik-%s.git" % p["name"]})
            self.assertLess(len(p["description"]), 200)
        self.assertTrue(out.endswith(", 6 plugins, valid\n"), out)

    def on_file_urls(self):
        """The five, on file:// urls, as `make local-marketplace` writes them,
        each on a planted checkout whose plugin.json matches."""
        data = copy.deepcopy(self.data)
        data["plugins"] = [p for p in data["plugins"] if p["name"] != "suite"]
        for p in data["plugins"]:
            p["source"]["url"] = Path(self.code, "agentik-" + p["name"]).as_uri()
        plant_all(self.code, data["plugins"])
        return data

    def test_the_suite_entry_each_break_is_one_line(self):
        at = len(self.data["plugins"]) - 1
        suite = lambda d: d["plugins"][at]
        cases = {
            "missing": (lambda d: d["plugins"].pop(at), "plugins lacks suite"),
            "url": (lambda d: suite(d)["source"].update(
                url="https://github.com/agentik-dev/agentik-suite.git"),
                "plugins[5] (suite): source.url is not the public url for agentik-commons"),
            "path": (lambda d: suite(d)["source"].update(path="plugin"),
                     "plugins[5] (suite): source.path is not 'plugins/suite'"),
            "version": (lambda d: suite(d).update(version="0.1"),
                        "plugins[5] (suite): %s" % VERSION_SET),
        }
        for name, (mutate, line) in cases.items():
            code, out, err = self.broken(mutate)
            self.assertEqual((code, out), (1, ""), name)
            self.assertEqual(len(err.splitlines()), 1, (name, err))
            self.assertTrue(err.rstrip("\n").endswith(": " + line), (name, err))
        # under --local suite is absent; present, it is one line, the rest valid
        data = self.on_file_urls()
        code, out, err = check("--local", self.write(data))
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.endswith(", 5 plugins, valid\n"), out)
        entry = copy.deepcopy(self.data["plugins"][at])
        entry["source"]["url"] = Path(self.code, "agentik-suite").as_uri()
        data["plugins"].append(entry)
        code, out, err = check("--local", self.write(data))
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(len(err.splitlines()), 1, err)
        self.assertTrue(err.rstrip("\n").endswith(
            ": plugins[5] (suite): suite is in a local file; this Mac installs the tools by name"), err)

    def broken(self, mutate):
        data = copy.deepcopy(self.data)
        mutate(data)
        return check(self.write(data))

    def test_each_broken_shape_exits_one(self):
        cases = {
            "name": lambda d: d.update(name="agentik-dev"),
            "owner": lambda d: d.pop("owner"),
            "four": lambda d: d["plugins"].pop(),
            "six": lambda d: d["plugins"].append(copy.deepcopy(d["plugins"][0])),
            "dup": lambda d: d["plugins"][1].update(name=d["plugins"][0]["name"]),
            "unknown": lambda d: d["plugins"][0].update(name="nosuch"),
            "kind": lambda d: d["plugins"][0]["source"].update(source="github"),
            "url": lambda d: d["plugins"][0]["source"].update(
                url=d["plugins"][1]["source"]["url"]),
            "http": lambda d: d["plugins"][0]["source"].update(
                url=d["plugins"][0]["source"]["url"].replace("https:", "http:")),
            "file": lambda d: d["plugins"][0]["source"].update(url="file:///x/agentik-session"),
            "path": lambda d: d["plugins"][0]["source"].update(path="."),
            "string": lambda d: d["plugins"][0].update(source="./plugin"),
            "version": lambda d: d["plugins"][0].update(version="1.2"),
            "list": lambda d: d.update(plugins={}),
        }
        for name, mutate in cases.items():
            code, out, err = self.broken(mutate)
            self.assertEqual((code, out), (1, ""), name)
            self.assertTrue(err.startswith("marketplace-check: "), name)
        err = self.broken(cases["version"])[2]
        self.assertTrue(err.rstrip("\n").endswith(
            ": plugins[0] (session): %s" % VERSION_SET), err)
        self.assertEqual(check(self.write("{"))[0], 1)
        self.assertEqual(check(self.write("[]"))[0], 1)

    def test_a_name_that_is_a_dict_or_a_list_is_problem_lines_not_a_traceback(self):
        for name in ({"x": 1}, ["x"]):
            for args in ((), ("--local",)):
                data = self.on_file_urls() if args else copy.deepcopy(self.data)
                data["plugins"][0]["name"] = name
                code, out, err = check(*args, self.write(data))
                self.assertEqual((code, out), (1, ""), (name, args))
                self.assertNotIn("Traceback", err)
                self.assertTrue(err and all(ln.startswith("marketplace-check: ")
                                            for ln in err.splitlines()), (name, args, err))

    def test_local_wants_file_urls(self):
        self.assertEqual(check("--local", str(FILE))[0], 1)
        data = self.on_file_urls()
        path = self.write(data)
        self.assertEqual(check("--local", path)[0], 0)
        self.assertEqual(check(path)[0], 1)
        data["plugins"][0]["source"]["url"] = "file://host/x/agentik-" + data["plugins"][0]["name"]
        self.assertEqual(check("--local", self.write(data))[0], 1)

    def test_local_takes_a_well_formed_extra_entry(self):
        data = self.on_file_urls()
        data["plugins"].append({
            "name": "extra", "description": "A made-up plugin.",
            "source": {"source": "git-subdir", "path": "plugin",
                       "url": Path(self.code, "agentik-extra").as_uri()}})
        plant(self.code, "extra", "A made-up plugin.")
        code, out, err = check("--local", self.write(data))
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.endswith(", 6 plugins, valid\n"), out)
        self.assertEqual(check(self.write(data))[0], 1)  # the published file: the six only
        cases = {
            "https": lambda e: e["source"].update(
                url="https://github.com/agentik-dev/agentik-extra.git"),
            "path": lambda e: e["source"].update(path="."),
            "kind": lambda e: e["source"].update(source="github"),
            "segment": lambda e: e["source"].update(url="file:///code/agentik-other"),
            "version": lambda e: e.update(version="1.2"),
            "name": lambda e: e.update(name="Extra"),
            "repeat": lambda e: (e.update(name="session"), e["source"].update(
                url="file:///code/agentik-session")),
        }
        for name, mutate in cases.items():
            broken = copy.deepcopy(data)
            mutate(broken["plugins"][-1])
            code, out, err = check("--local", self.write(broken))
            self.assertEqual((code, out), (1, ""), name)
            self.assertTrue(err.startswith("marketplace-check: "), name)
            if name == "version":
                self.assertTrue(err.rstrip("\n").endswith(
                    ": plugins[5] (extra): %s" % VERSION_SET), err)
        del data["plugins"][0]  # the five are still required
        self.assertEqual(check("--local", self.write(data))[0], 1)

    def test_usage_exits_two(self):
        for args in (("--bogus",), ("a", "b"), ("--local", "--local"),
                     (os.path.join(self.tmp.name, "missing.json"),)):
            code, out, _ = check(*args)
            self.assertEqual((code, out), (2, ""), args)
        self.assertEqual(check("--help")[0], 0)
        merge = subprocess.run([str(ROOT / "scripts" / "local-marketplace"), "a", "b", "c"],
                               capture_output=True, text=True)
        self.assertEqual((merge.returncode, merge.stdout), (2, ""))

    def make_local(self, overlay):
        """`make local-marketplace` with every input under the temp dir, the
        owner's overlay never among them."""
        out = os.path.join(self.tmp.name, "market")
        code_dir = os.path.join(self.tmp.name, "code")
        plant_all(code_dir, self.data["plugins"])
        p = subprocess.run(["make", "-s", "-C", str(ROOT), "local-marketplace",
                            "AGENTIK_MARKETPLACE_DIR=" + out, "AGENTIK_CODE=" + code_dir,
                            "AGENTIK_MARKETPLACE_OVERLAY=" + overlay],
                           capture_output=True, text=True)
        return p, Path(out, ".claude-plugin", "marketplace.json"), code_dir

    def test_make_local_marketplace_absent_overlay(self):
        p, path, code_dir = self.make_local(os.path.join(self.tmp.name, "none.json"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(p.stdout.endswith(", 5 plugins, valid\n"), p.stdout)
        written = json.loads(path.read_text())
        urls = {p["name"]: p["source"]["url"] for p in written["plugins"]}
        self.assertEqual(urls, {t: Path(code_dir, "agentik-" + t).as_uri() for t in TOOLS})
        # today's output, byte for byte: the published file, less suite, with file:// urls
        expected = copy.deepcopy(self.data)
        expected["plugins"] = [p for p in expected["plugins"] if p["name"] != "suite"]
        for p in expected["plugins"]:
            p["source"]["url"] = urls[p["name"]]
        self.assertEqual(path.read_bytes(), (json.dumps(expected, indent=2) + "\n").encode())

    def test_make_local_marketplace_overlay_adds_extra(self):
        extra = {"name": "extra", "source": {
                     "source": "git-subdir", "path": "plugin",
                     "url": "https://github.com/agentik-dev/agentik-extra.git"},
                 "description": "A made-up plugin whose repo is not public."}
        plant(os.path.join(self.tmp.name, "code"), "extra", extra["description"])
        p, path, code_dir = self.make_local(self.write({"plugins": [extra]}, "overlay.json"))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(p.stdout.endswith(", 6 plugins, valid\n"), p.stdout)
        plugins = json.loads(path.read_text())["plugins"]
        self.assertEqual(len(plugins), 6)
        self.assertEqual(plugins[5]["source"]["url"], Path(code_dir, "agentik-extra").as_uri())
        for p in plugins:
            p["source"]["url"] = "https://github.com/agentik-dev/agentik-%s.git" % p["name"]
        five = [p for p in self.data["plugins"] if p["name"] != "suite"]
        self.assertEqual(plugins, five + [extra])  # the five unchanged, suite left out

    def test_make_local_marketplace_bad_overlay_fails(self):
        p, path, _ = self.make_local(os.path.join(self.tmp.name, "none.json"))
        self.assertEqual(p.returncode, 0, p.stderr)
        before = path.read_bytes()
        os.mkdir(os.path.join(self.tmp.name, "dir.json"))
        unwritten = {
            "not JSON": self.write("{", "o1.json"),
            "no plugins": self.write({"plugin": []}, "o2.json"),
            "a list": self.write([], "o3.json"),
            "plugins an object": self.write({"plugins": {}}, "o4.json"),
            "unreadable": os.path.join(self.tmp.name, "dir.json"),
        }
        for name, overlay in unwritten.items():
            p, _, _ = self.make_local(overlay)
            self.assertNotEqual(p.returncode, 0, name)
            self.assertIn("local-marketplace: ", p.stderr, name)
            self.assertEqual(path.read_bytes(), before, name)  # nothing new written
        session = next(e for e in self.data["plugins"] if e["name"] == "session")
        p, _, _ = self.make_local(self.write({"plugins": [session]}, "o5.json"))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("plugin name session appears 2 times", p.stderr)

    def test_overlay_nan_refused(self):
        extra = {"name": "extra", "description": "@",
                 "source": {"source": "git-subdir", "path": "plugin",
                            "url": "https://github.com/agentik-dev/agentik-extra.git"}}
        described = json.dumps(self.data["plugins"][0]["description"])
        for constant in ("NaN", "Infinity", "-Infinity"):
            text = json.dumps({"plugins": [extra]}).replace('"@"', constant)
            p, path, _ = self.make_local(self.write(text, "overlay.json"))
            self.assertNotEqual(p.returncode, 0, constant)
            self.assertIn("local-marketplace: ", p.stderr, constant)
            self.assertIn("not JSON", p.stderr, constant)
            self.assertFalse(path.parent.exists(), constant)  # no folder made
            published = json.dumps(self.data).replace(described, constant, 1)
            code, out, err = check(self.write(published))
            self.assertEqual((code, out), (1, ""), constant)
            self.assertIn("not JSON", err, constant)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads a mode-000 folder")
    def test_overlay_in_an_unreadable_folder_refused(self):
        locked = os.path.join(self.tmp.name, "locked")
        os.mkdir(locked)
        overlay = self.write({"plugins": [EXTRA]}, os.path.join("locked", "overlay.json"))
        os.chmod(locked, 0)
        try:
            p, path, _ = self.make_local(overlay)
        finally:
            os.chmod(locked, 0o755)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("local-marketplace: cannot read ", p.stderr)
        self.assertFalse(path.parent.exists())  # no folder made



class NoEntryVersionTest(unittest.TestCase):
    """Packet m1, M1 to M7: no entry holds a `version`; plugin.json is the one pin."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bare = json.loads(FILE.read_text())
        for plugin in self.bare["plugins"]:
            plugin.pop("version", None)
        self.code = os.path.join(self.tmp.name, "code")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, data, name="m.json"):
        path = os.path.join(self.tmp.name, name)
        Path(path).write_text(json.dumps(data))
        return path

    def five_local(self):
        data = json.loads(json.dumps(self.bare))
        data["plugins"] = [p for p in data["plugins"] if p["name"] != "suite"]
        for plugin in data["plugins"]:
            plugin["source"]["url"] = Path(self.code, "agentik-" + plugin["name"]).as_uri()
        plant_all(self.code, data["plugins"])
        return data

    def test_m1_no_committed_entry_holds_a_version(self):
        data = json.loads(FILE.read_text())
        self.assertEqual([p["name"] for p in data["plugins"] if "version" in p], [])

    def test_m2_the_six_without_a_version_are_valid(self):
        code, out, err = check(self.write(self.bare))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("6 plugins, valid", out)

    def test_m3_a_version_on_an_entry_is_one_problem_line(self):
        for index, name in ((0, "session"), (5, "suite")):
            with self.subTest(name=name):
                data = json.loads(json.dumps(self.bare))
                self.assertEqual(data["plugins"][index]["name"], name)
                data["plugins"][index]["version"] = "1.2.3"
                code, out, err = check(self.write(data))
                self.assertEqual((code, out), (1, ""))
                self.assertEqual(err.count("\n"), 1, err)
                self.assertIn("plugins[%d] (%s): version is set" % (index, name), err)
                self.assertIn("plugin.json", err)

    def test_m4_local_holds_the_same_rule(self):
        data = self.five_local()
        code, out, err = check("--local", self.write(data))
        self.assertEqual((code, err), (0, ""))
        data["plugins"].append(dict(EXTRA, version="0.1.0", source=dict(
            EXTRA["source"], url=Path(self.code, "agentik-extra").as_uri())))
        plant(self.code, "extra", EXTRA["description"])
        code, out, err = check("--local", self.write(data))
        self.assertEqual(code, 1)
        self.assertEqual(err.count("\n"), 1, err)
        self.assertIn("plugins[5] (extra): version is set", err)

    def test_m5_local_marketplace_writes_no_version_an_overlays_dropped(self):
        published = self.write(json.loads(FILE.read_text()), "published.json")
        overlay = self.write({"plugins": [dict(EXTRA, version="0.1.0")]}, "overlay.json")
        out = os.path.join(self.tmp.name, "out", ".claude-plugin", "marketplace.json")
        os.makedirs(os.path.dirname(out))
        plant_all(self.code, json.loads(FILE.read_text())["plugins"] + [EXTRA])
        p = subprocess.run([sys.executable, str(LOCAL), published,
                            os.path.join(self.tmp.name, "code"), overlay, out],
                           capture_output=True, text=True, cwd=ROOT)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        written = json.loads(Path(out).read_text())
        self.assertEqual(len(written["plugins"]), 6)  # the five and the overlay's
        self.assertEqual([e["name"] for e in written["plugins"] if "version" in e], [])
        self.assertEqual(check("--local", out)[0], 0)

    def test_m6_the_versions_compare_is_gone(self):
        self.assertFalse((ROOT / "scripts" / GONE).exists())
        self.assertFalse((ROOT / "tests" / "test_marketplace_versions.py").exists())
        make = (ROOT / "Makefile").read_text()
        self.assertNotIn(GONE, make)
        self.assertNotIn("\nversions:", make)
        phony = [line for line in make.splitlines() if line.startswith(".PHONY:")]
        self.assertTrue(phony)
        self.assertNotIn("versions", " ".join(phony).split())

    def test_m7_the_docs_and_the_probe_name_one_pin(self):
        for name in ("README.md", "GUIDE.md"):
            text = (ROOT / name).read_text()
            with self.subTest(name=name):
                self.assertNotIn(GONE, text)
                self.assertNotIn(GONE_TARGET, text)
        self.assertNotIn("description, version}]", (ROOT / "GUIDE.md").read_text())
        probe = (ROOT / "scripts" / "suite-probe").read_text()
        self.assertNotIn("left at the", probe)
        self.assertIn("Every `version` is plugin.json's",
                      " ".join((ROOT / "scripts" / "marketplace-check").read_text().split()))


class DescriptionTest(unittest.TestCase):
    """Packet ux15-plugin-descs: the marketplace's description is the source. R1:
    `--local` holds each checkout's plugin.json to it; R2: the plain check holds
    the plugins this repo holds to theirs in the published file."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = json.loads(FILE.read_text())
        self.code = os.path.join(self.tmp.name, "code")
        self.five = [p for p in self.data["plugins"] if p["name"] != "suite"]
        for p in self.five:
            p["source"]["url"] = Path(self.code, "agentik-" + p["name"]).as_uri()

    def tearDown(self):
        self.tmp.cleanup()

    def check_local(self):
        path = os.path.join(self.tmp.name, "m.json")
        Path(path).write_text(json.dumps(dict(self.data, plugins=self.five)))
        return check("--local", path)

    def test_r1_matching_checkouts_pass(self):
        plant_all(self.code, self.five)
        code, out, err = self.check_local()
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.endswith(", 5 plugins, valid\n"), out)

    def test_r1_a_drifted_plugin_json_fails_naming_it_and_both_texts(self):
        plant_all(self.code, self.five)
        at = [p["name"] for p in self.five].index("relay")
        manifest = plant(self.code, "relay", "Resume a stopped run with /relay:resume")
        code, out, err = self.check_local()
        self.assertEqual((code, out), (1, ""))
        lines = err.splitlines()
        self.assertEqual(len(lines), 3, err)
        where = "plugins[%d] (relay): " % at
        self.assertTrue(all(where in line for line in lines), err)
        self.assertIn("description differs from the marketplace's", lines[0])
        self.assertTrue(lines[1].endswith(
            "marketplace: %s" % json.dumps(self.five[at]["description"])), err)
        self.assertTrue(lines[2].endswith(
            "%s: %s" % (manifest, json.dumps("Resume a stopped run with /relay:resume"))), err)
        plant(self.code, "relay", None)  # no description at all is a drift too
        code, _, err = self.check_local()
        self.assertEqual(code, 1)
        self.assertTrue(err.splitlines()[2].endswith(": (none)"), err)

    def test_r1_a_missing_checkout_fails_with_its_own_line(self):
        plant_all(self.code, [p for p in self.five if p["name"] != "agents"])
        at = [p["name"] for p in self.five].index("agents")
        code, out, err = self.check_local()
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(len(err.splitlines()), 1, err)
        self.assertIn("plugins[%d] (agents): no checkout at %s"
                      % (at, Path(self.code, "agentik-agents")), err)

    def test_r1_an_unreadable_plugin_json_fails_with_its_own_line(self):
        plant_all(self.code, self.five)
        manifest = Path(self.code, "agentik-session", "plugin", ".claude-plugin", "plugin.json")
        for text, said in (("{", "is not JSON"), ("[]", "is not an object")):
            manifest.write_text(text)
            code, out, err = self.check_local()
            self.assertEqual((code, out), (1, ""), text)
            self.assertEqual(len(err.splitlines()), 1, err)
            self.assertIn("plugins[0] (session): %s %s" % (manifest, said), err)
        manifest.unlink()
        code, out, err = self.check_local()
        self.assertEqual(len(err.splitlines()), 1, err)
        self.assertIn("plugins[0] (session): cannot read %s" % manifest, err)

    def copy_of_commons(self):
        """This repo's check, its published file and its own plugins' manifests, in a
        temp folder."""
        repo = Path(self.tmp.name, "commons")
        for rel in ("scripts/marketplace-check", ".claude-plugin/marketplace.json"):
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, repo / rel)
        for manifest in ROOT.glob("plugins/*/.claude-plugin/plugin.json"):
            rel = manifest.relative_to(ROOT)
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(manifest, repo / rel)
        return repo

    def run_copy(self, repo):
        p = subprocess.run([sys.executable, str(repo / "scripts" / "marketplace-check")],
                           capture_output=True, text=True, cwd=repo)
        return p.returncode, p.stdout, p.stderr

    def test_r2_the_committed_suite_matches_its_entry(self):
        entry = next(p for p in self.data["plugins"] if p["name"] == "suite")
        manifest = json.loads((ROOT / "plugins/suite/.claude-plugin/plugin.json").read_text())
        self.assertEqual(manifest["description"], entry["description"])

    def test_r2_a_drifted_commons_plugin_fails_the_plain_check(self):
        repo = self.copy_of_commons()
        self.assertEqual(self.run_copy(repo)[0], 0)
        manifest = repo / "plugins/suite/.claude-plugin/plugin.json"
        data = json.loads(manifest.read_text())
        data["description"] = "The suite in one install."
        manifest.write_text(json.dumps(data))
        code, out, err = self.run_copy(repo)
        self.assertEqual((code, out), (1, ""))
        lines = err.splitlines()
        self.assertEqual(len(lines), 3, err)
        self.assertTrue(all("plugins[5] (suite): " in line for line in lines), err)
        self.assertTrue(lines[2].endswith(json.dumps("The suite in one install.")), err)
        # a fixture published file in a temp folder is held to this repo's plugins
        published = json.loads(FILE.read_text())
        published["plugins"][5]["description"] = "Something else."
        path = os.path.join(self.tmp.name, "m.json")
        Path(path).write_text(json.dumps(published))
        code, _, err = check(path)
        self.assertEqual(code, 1)
        self.assertIn("plugins[5] (suite): plugin.json's description differs", err)
        shutil.rmtree(repo / "plugins")
        code, _, err = self.run_copy(repo)
        self.assertEqual(code, 1)
        self.assertIn("plugins[5] (suite): cannot read ", err)


if __name__ == "__main__":
    unittest.main()
