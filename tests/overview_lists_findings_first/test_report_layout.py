import json
import subprocess
import sys

from stay_safe.report import inspect, render
from tests.support import INCOMPLETE
from tests.support import ConfigCase, ROOT, section

AFTER = ('approval_policy = "never"\nsandbox_mode = "read-only"\nprofile = "work"\nfuture_setting = 1\n'
         '[mcp_servers.github]\ncommand = "seed-command"\n')
EMPTY_FINDINGS = ("None of stay-safe's rules matched your settings. That doesn't mean your setup is safe: "
                  "see what stay-safe didn't check and what this report can't see, below.")
EMPTY_GAPS = ("stay-safe checked every setting it supports in the files it read. What this report can't see, below, "
              "still applies.")
HEADINGS = ["## Findings", "## Not checked", "## Your setup", "## Sources", "## What this report can't see"]
CANT_SEE = [
    "- Settings you choose in the app or with command-line flags can override your config. "
    "Check how you start Codex. If you select a separate profile file with `--profile`, "
    "that file can override your main config. Run stay-safe with `--config` and the path "
    "to that file to inspect it separately.",
    "- Whether connections work, or what Codex actually allows when it runs: stay-safe only reads files; it doesn't "
    "start Codex or contact any service. Watch what Codex asks before it acts.",
    "- Private values such as commands, addresses and tokens are left out, but names like `github` are shown as "
    "written: names can identify a project or a person, so check them before sharing.",
]


class ReportLayoutTests(ConfigCase):
    def run_cli(self, text, format_name="markdown"):
        run = subprocess.run([sys.executable, "-B", "-m", "stay_safe", "--config", str(self.config(text)),
                              "--format", format_name], cwd=ROOT, env={}, text=True, capture_output=True, timeout=10)
        self.assertEqual(run.stderr, INCOMPLETE if run.returncode == 2 else "")
        return run

    def test_report_keeps_results_and_limits_visible(self):
        run = self.run_cli(AFTER)
        self.assertEqual(run.returncode, 2)
        self.assertIn("4 findings, 2 things not checked.", run.stdout)
        for heading in HEADINGS:
            self.assertTrue(section(run.stdout, heading.removeprefix("## ")))
        limits = section(run.stdout, "What this report can't see")
        for warning in CANT_SEE:
            self.assertIn(warning, limits)
        self.assertIn("docs/report.md#full-scope)", limits)

    def test_summary_counts_one_and_none_and_empty_sections_say_what_that_means(self):
        one = self.run_cli('approval_policy = "never"\nshell_environment_policy = { inherit = "none" }\n')
        self.assertEqual(one.returncode, 2)
        self.assertIn("1 finding, 1 thing not checked.", one.stdout.splitlines())
        none = self.run_cli('approval_policy = "on-request"\nsandbox_mode = "read-only"\n'
                            'shell_environment_policy = { inherit = "none" }\n')
        self.assertEqual(none.returncode, 0)
        self.assertIn("0 findings, 0 things not checked.", none.stdout.splitlines())
        self.assertEqual(section(none.stdout, "Findings"), EMPTY_FINDINGS)
        self.assertEqual(section(none.stdout, "Sources"), "No findings, so there are no rule sources to link.")
        self.assertEqual(section(none.stdout, "Not checked"),
                         EMPTY_GAPS)

    def test_empty_section_text_follows_its_own_section_and_the_count_includes_every_gap(self):
        self.require_no_system_folder()
        findings_only = self.run_cli('approval_policy = "never"\nsandbox_mode = "read-only"\n'
                                     'shell_environment_policy = { inherit = "none" }\n')
        self.assertIn("1 finding, 0 things not checked.", findings_only.stdout.splitlines())
        self.assertNotIn(EMPTY_FINDINGS, section(findings_only.stdout, "Findings"))
        self.assertEqual(section(findings_only.stdout, "Not checked"), EMPTY_GAPS)
        gaps_only = self.run_cli('approval_policy = "on-request"\nshell_environment_policy = { inherit = "none" }\n')
        self.assertIn("0 findings, 1 thing not checked.", gaps_only.stdout.splitlines())
        self.assertEqual(section(gaps_only.stdout, "Findings"), EMPTY_FINDINGS)
        self.assertNotIn(EMPTY_GAPS, section(gaps_only.stdout, "Not checked"))
        home = self.root / "codex-home"
        home.mkdir()
        (home / "config.toml").write_text('approval_policy = "on-request"\nsandbox_mode = "read-only"\n'
                                          'shell_environment_policy = { inherit = "none" }\n')
        (home / "hooks.json").write_text("{}")
        runs = [subprocess.run([sys.executable, "-B", "-m", "stay_safe", "--format", f], cwd=ROOT,
                               env={"HOME": str(self.root), "CODEX_HOME": str(home)}, text=True, capture_output=True, timeout=10)
                for f in ("json", "markdown")]
        self.assertEqual(len(json.loads(runs[0].stdout)["inspection_gaps"]), 1)
        self.assertIn("0 findings, 1 thing not checked.", runs[1].stdout.splitlines())

    def test_fixing_server_switches_one_at_a_time_removes_only_the_completed_edits(self):
        settings = ('approval_policy = "on-request"\nsandbox_mode = "read-only"\n'
                    'shell_environment_policy.inherit = "none"\n'
                    '[mcp_servers.docs]\ncommand = "fixture-program"\nenabled = {}\n'
                    '[mcp_servers.calendar]\nurl = "https://fixture.invalid"\nenabled = {}\n')
        for docs, calendar, broken in (('"false"', '"false"', {"docs", "calendar"}),
                                      ("false", '"false"', {"calendar"}), ("false", "false", set())):
            with self.subTest(broken=broken):
                run = self.run_cli(settings.format(docs, calendar))
                self.assertEqual(run.returncode, 2 if broken else 0)
                opening, heading, details = run.stdout.partition("## Findings (0)")
                self.assertTrue(heading)
                total = len(broken)
                prefix = {2: "2 config problems, ", 1: "1 config problem, ", 0: ""}[total]
                self.assertIn(prefix + "0 findings, 0 things not checked.", opening.splitlines())
                self.assertEqual("Codex can't load your config file" in run.stdout, bool(broken))
                self.assertEqual("## Problems in your config file" in opening, bool(broken))
                if broken:
                    problems = section(run.stdout, "Problems in your config file")
                    self.assertIn("remove the quotes", problems.lower())
                for name in ("docs", "calendar"):
                    location = f"`[mcp_servers.{name}]`"
                    if name in broken:
                        self.assertEqual(problems.count(location), 1)
                        self.assertIn(f"Under {location}, remove the quotes and use `enabled = false` "
                                      "to turn the server off.", problems)
                    else:
                        self.assertNotIn(location, opening)
                        self.assertIn(f"MCP server `{name}`: off", details)
                self.assertNotIn("fixture-program", run.stdout)
                self.assertNotIn("fixture.invalid", run.stdout)

    def server_switch_report(self, value):
        settings = ('[mcp_servers."team.git"]\nurl = "https://fixture.invalid"\nenabled = ')
        return render(inspect([self.config(settings + value)]))

    def test_quoted_true_shows_the_unquoted_edit_to_turn_the_server_on(self):
        problem = section(self.server_switch_report('"true"'), "Problems in your config file")
        self.assertIn('Under `[mcp_servers."team.git"]`, remove the quotes and use `enabled = true` '
                      'to turn the server on.', problem)
        self.assertNotIn("`enabled = false`", problem)

    def test_an_unrecognized_switch_value_offers_both_unquoted_choices(self):
        for value in ('"private-setting-value"', '["private-setting-value"]', "1"):
            with self.subTest(value=value):
                report = self.server_switch_report(value)
                problem = section(report, "Problems in your config file")
                self.assertIn('Under `[mcp_servers."team.git"]`, use `enabled = false` to turn the server off '
                              'or `enabled = true` to turn it on.', problem)
                self.assertIn("unquoted", problem)
                self.assertNotIn("private-setting-value", report)

    def test_server_switch_edits_for_private_names_identify_the_table_without_revealing_the_name(self):
        config = self.config('[mcp_servers]\nother = 1\n[mcp_servers.visible]\nurl = "example"\n'
                             '[mcp_servers."sk-private-first"]\nenabled = "false"\n'
                             '[mcp_servers."sk-private-second"]\nenabled = "true"\n')
        report = render(inspect([config]))
        problems = section(report, "Problems in your config file")
        self.assertIn("server table 2 (name withheld), remove the quotes and use `enabled = false`", problems)
        self.assertIn("server table 3 (name withheld), remove the quotes and use `enabled = true`", problems)
        self.assertNotIn("sk-private", report)

    def test_rejected_server_header_opens_with_the_edit_and_counts_once(self):
        settings = ('approval_policy = "on-request"\nsandbox_mode = "read-only"\n'
                    'shell_environment_policy.inherit = "none"\n[mcp_servers."team.git"]\n'
                    'command = "fixture-program"\nhttp_headers = { Accept = "private-value" }\n')
        run = self.run_cli(settings)
        self.assertEqual(run.returncode, 2)
        opening, heading, details = run.stdout.partition("## Findings (0)")
        self.assertTrue(heading)
        self.assertIn("1 config problem, 0 findings, 0 things not checked.", opening)
        self.assertIn("## Problems in your config file (1)", opening)
        self.assertIn("The `team.git` server uses `command` to start a program", opening)
        self.assertIn("only to servers that connect over HTTP", opening)
        self.assertIn('remove `http_headers` from `[mcp_servers."team.git"]`', opening)
        self.assertIn("## Not checked (0)", details)
        self.assertNotIn("http_headers", details.split("## Your setup")[0])
        self.assertNotIn("private-value", run.stdout)

    def test_fixing_only_the_header_keeps_the_folder_question_and_reveals_the_program(self):
        settings = ('approval_policy = "on-request"\nshell_environment_policy.inherit = "none"\n'
                    '[mcp_servers.git]\ncommand = "fixture-program"\n')
        for header, counts, total in (("http_headers = {}\n", "1 config problem, 0 findings", 0),
                                      ("", "2 findings", 2)):
            with self.subTest(header=header):
                run = self.run_cli(settings + header)
                self.assertEqual(run.returncode, 2)
                opening, heading, details = run.stdout.partition(f"## Findings ({total})")
                self.assertTrue(heading)
                self.assertIn(counts + ", 1 thing not checked.", opening)
                self.assertIn("Which folders can Codex change?", opening)
                self.assertIn("leaves `sandbox_mode` unset", opening)
                self.assertIn("`/status`", opening)
                self.assertIn("folders the session can write to", opening)
                self.assertIn("## Not checked (1)", details)
                self.assertEqual("After fixing" in opening, bool(header))
                self.assertEqual("Problems in your config file" in opening, bool(header))
                self.assertEqual("remove `http_headers` from `[mcp_servers.git]`" in opening, bool(header))
                self.assertEqual("Your `git` MCP server can start a program on your computer." in opening, not header)

    def test_only_the_file_with_the_rejected_header_gets_the_repair_first_instruction(self):
        settings = 'approval_policy = "on-request"\nshell_environment_policy.inherit = "none"\n'
        broken = self.config(settings + '[mcp_servers.git]\ncommand = "fixture-program"\nhttp_headers = {}\n', "a.toml")
        valid = self.config(settings, "b.toml")
        for paths in ([broken, valid], [valid, broken]):
            with self.subTest(first=paths[0].name):
                opening = render(inspect(paths)).split("## Findings (", 1)[0]
                for index, path in enumerate(paths, 1):
                    start = f"**Which folders can Codex change?** `config-{index}`"
                    question = next(p for p in opening.split("\n\n") if p.startswith(start))
                    self.assertIn("`/status`", question)
                    self.assertEqual("After fixing" in question, path == broken)
