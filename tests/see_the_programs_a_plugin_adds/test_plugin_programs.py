import json
import os
import subprocess
import sys
import tempfile

from tests.support import ROOT, run_home
from tests.see_the_hooks_a_plugin_adds.test_plugin_hooks import LABEL, PluginHookCase
from tests.see_the_hooks_a_plugin_adds.test_plugin_reads import SCAN

LINE = ("- Programs Claude can run as commands while the plugin is on: `fmt-all`, `lint.sh`")
UNREAD = ("plugin-1-bin: stay-safe couldn't list the `bin` folder in the cached copy of " + LABEL + ", so that "
          "plugin's programs stay unlisted. It must be a folder, with no symbolic link on the way.")


class PluginProgramCase(PluginHookCase):
    def bin_case(self, name, programs=(), user=None):
        home, folder, install = self.case(name, user=user)
        if programs is not None:
            (install / "bin").mkdir()
            for program in programs:
                (install / "bin" / program).write_text("#!/bin/sh\necho seed-private\n", encoding="utf-8")
                (install / "bin" / program).chmod(0o755)
        return home, folder, install

    def programs(self, report):
        return [(e["source"], e["name"], e["kind"], e["observations"]) for e in report["catalog"]
                if e["source"].endswith("-bin")]


class PluginProgramTests(PluginProgramCase):
    def test_two_programs_are_one_entry_naming_the_plugin_and_both_programs_with_no_finding(self):
        home, folder, install = self.bin_case("two", ("lint.sh", "fmt-all"))
        run, report, gaps = self.scan(home, folder)
        self.assertEqual((report["risks"], gaps), ([], []))
        self.assertEqual(self.programs(report), [("plugin-1-bin", "bin", "plugin programs",
                                                  ["programs: fmt-all, lint.sh"])])
        markdown = run_home(home, "--agent", "claude", "--format", "markdown", cwd=folder).stdout
        self.assertIn("**Plugin file `bin/ (cached copy of convex@seed-market)` (`plugin-1-bin`)**\n" + LINE + "\n",
                      markdown)
        for arguments in ((), ("--format", "markdown"), ("--format", "json"), ("--format", "sarif")):
            shown = run_home(home, *arguments, cwd=folder)
            for private in ("seed-private", str(install)):
                self.assertNotIn(private, shown.stdout + shown.stderr)

    def test_a_name_that_is_not_safe_to_show_is_counted_as_withheld(self):
        home, folder, _ = self.bin_case("withheld", ("fmt-all", "seed private name", "seed$secret"))
        run, report, gaps = self.scan(home, folder)
        self.assertEqual(self.programs(report), [("plugin-1-bin", "bin", "plugin programs",
                                                  ["programs: fmt-all", "2 names withheld"])])
        markdown = run_home(home, "--agent", "claude", "--format", "markdown", cwd=folder).stdout
        self.assertIn("- Programs Claude can run as commands while the plugin is on: `fmt-all`, and 2 names "
                      "stay-safe withholds\n", markdown)
        for arguments in ((), ("--format", "markdown"), ("--format", "json"), ("--format", "sarif")):
            shown = run_home(home, *arguments, cwd=folder)
            for private in ("seed private", "secret"):
                self.assertNotIn(private, shown.stdout + shown.stderr)

    def test_a_plugin_that_is_installed_but_turned_off_lists_no_programs(self):
        home, folder, _ = self.bin_case("off", ("fmt-all",), user={"enabledPlugins": {"convex@seed-market": False}})
        run, report, gaps = self.scan(home, folder)
        self.assertEqual((self.programs(report), gaps), ([], []))

    def test_a_missing_or_empty_bin_folder_lists_nothing_and_gives_no_gap(self):
        for name, programs in (("missing", None), ("empty", ())):
            with self.subTest(name=name):
                home, folder, _ = self.bin_case(name, programs)
                run, report, gaps = self.scan(home, folder)
                self.assertEqual((self.programs(report), gaps), ([], []))

    def test_a_symlinked_or_regular_file_bin_gives_one_gap_and_lists_nothing_through_it(self):
        for name in ("link", "file"):
            with self.subTest(name=name):
                home, folder, install = self.bin_case(name, None)
                if name == "link":
                    outside = self.root / "outside-bin"
                    outside.mkdir()
                    (outside / "fmt-all").write_text("seed", encoding="utf-8")
                    (install / "bin").symlink_to(outside)
                else:
                    (install / "bin").write_text("fmt-all", encoding="utf-8")
                run, report, gaps = self.scan(home, folder)
                self.assertEqual((self.programs(report), report["risks"], gaps), ([], [], [UNREAD]))
                markdown = run_home(home, "--agent", "claude", "--format", "markdown", cwd=folder).stdout
                self.assertNotIn("fmt-all", markdown)

    def test_the_scan_opens_no_file_in_bin_and_starts_no_process(self):
        home, folder, install = self.bin_case("audit", ("fmt-all",))
        record = self.root / "record.json"
        bytecode = tempfile.TemporaryDirectory()
        self.addCleanup(bytecode.cleanup)
        run = subprocess.run([sys.executable, "-B", "-c", SCAN, str(record)], cwd=folder,
                             env={"HOME": str(home), "PYTHONPATH": str(ROOT), "PYTHONPYCACHEPREFIX": bytecode.name},
                             capture_output=True, text=True, timeout=10)
        seen = json.loads(record.read_text(encoding="utf-8"))
        self.assertEqual(seen["started"], [])
        self.assertIn("bin", seen["opened"])
        self.assertEqual([path for path in seen["opened"] if "fmt-all" in path], [])
        self.assertEqual(self.programs(json.loads(run.stdout)),
                         [("plugin-1-bin", "bin", "plugin programs", ["programs: fmt-all"])])
