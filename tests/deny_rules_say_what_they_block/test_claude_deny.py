import json

from tests.support import INCOMPLETE, ConfigCase, ReportRuns, section

BROAD = "This file has an allow rule for every Bash command."
NARROW = "This file has an allow rule for matching Bash commands."
DENY_GAP = ("settings-1: permissions.deny contains rules that can take precedence over allow. "
            "Their matches were not checked.")
PRIVATE = "private-synthetic-tool"


class ClaudeDenyTests(ConfigCase, ReportRuns):
    def scan(self, permissions, code=0):
        path = self.config(json.dumps({"permissions": {"defaultMode": "default", **permissions},
                                       "sandbox": {"enabled": False}}), "settings.json")
        args = ("--agent", "claude", "--config", str(path))
        stderr = INCOMPLETE if code else ""
        data = self.run_cli(*args, "--format", "json")
        self.assertEqual((data.returncode, data.stderr), (code, stderr))
        markdown = self.run_cli(*args, "--format", "markdown")
        self.assertEqual((markdown.returncode, markdown.stderr), (code, stderr))
        for output in (data.stdout, markdown.stdout):
            self.assertNotIn(PRIVATE, output)
        report = json.loads(data.stdout)
        return report, [risk["explanation"] for risk in report["risks"]], markdown.stdout

    def test_a_whole_tool_bash_deny_leads_the_allowance_finding_with_the_block(self):
        for deny in ("Bash", "Bash(*)"):
            for allow, setup in (("Bash", "`Bash`, every command"), ("Bash(*)", "`Bash`, every command"),
                                 (f"Bash({PRIVATE} *)", "`Bash`")):
                with self.subTest(deny=deny, allow=allow):
                    report, leads, md = self.scan({"allow": ["WebFetch(domain:example.com)", allow],
                                                   "deny": [deny]})
                    self.assertEqual(report["inspection_gaps"], [])
                    self.assertEqual(leads, ["This file has a WebFetch allow rule for matching domains.",
                                             "This file blocks Claude Code from using Bash."])
                    details = section(md, "Claude Code findings")
                    self.assertIn("**This file blocks Claude Code from using Bash.** Claude Code checks deny rules "
                                  "before allow rules, so this allow rule has no effect while rule 1 of "
                                  "`permissions.deny` stays.", details)
                    self.assertIn(f"*What to do:* Leave `{deny}` in `permissions.deny` to keep it blocked. You can "
                                  "remove rule 2 from `permissions.allow` without lifting the block.", details)
                    self.assertEqual(section(md, "Claude Code setup").splitlines()[1:], [
                        "- Permission mode: `default` (asks before most actions)",
                        "- Deny rule 1: `Bash`, blocks Claude Code from using Bash",
                        "- Allow rule 1: `WebFetch`, some addresses (left out)",
                        f"- Allow rule 2: {setup}, blocked by deny rule 1 (`{deny}`)",
                        "- Sandbox: off",
                    ])

    def test_removing_the_allowance_keeps_the_block_without_a_gap(self):
        report, leads, md = self.scan({"deny": ["Bash"]})
        self.assertEqual((report["inspection_gaps"], leads), ([], []))
        self.assertNotIn("Review this part of your setup yourself.", md)
        self.assertIn("\n- Deny rule 1: `Bash`, blocks Claude Code from using Bash\n", md)

    def test_a_scoped_bash_deny_names_its_position_and_what_the_allowance_still_covers(self):
        for deny, note in (
                ([f"Bash({PRIVATE} status)"],
                 "Rule 1 in permissions.deny blocks matching Bash commands, and this allow rule still covers the "
                 "others. Its matches were not checked."),
                (["WebFetch", f"Bash({PRIVATE} status)", f"Bash({PRIVATE} push)"],
                 "Rules 2 and 3 in permissions.deny block matching Bash commands, and this allow rule still covers "
                 "the others. Their matches were not checked.")):
            for allow, lead in (("Bash(*)", BROAD), (f"Bash({PRIVATE} *)", NARROW)):
                with self.subTest(deny=deny, allow=allow):
                    report, leads, md = self.scan({"allow": [allow], "deny": deny}, code=2)
                    self.assertEqual(report["inspection_gaps"], [DENY_GAP])
                    self.assertEqual(leads, [f"{lead} {note}"])
                    self.assertIn(f"1. [{lead} {note}]", md)

    def test_a_deny_rule_for_another_tool_leaves_the_bash_allowance_unchanged(self):
        report, leads, md = self.scan({"allow": ["Bash(*)"], "deny": ["WebFetch"]})
        self.assertEqual((report["inspection_gaps"], leads), ([], [BROAD]))
        self.assertIn("\n- Deny rule 1: `WebFetch`, blocks Claude Code from using WebFetch\n"
                      "- Allow rule 1: `Bash`, every command\n", md)

        report, leads, _ = self.scan({"allow": ["Bash(*)"], "deny": [f"Read({PRIVATE})"]}, code=2)
        self.assertEqual((report["inspection_gaps"], leads), ([DENY_GAP], [BROAD]))

        report, leads, md = self.scan({"allow": ["Bash(*)", "WebFetch"], "deny": ["WebFetch"]})
        self.assertEqual((report["inspection_gaps"], leads),
                         ([], [BROAD, "This file blocks Claude Code from using WebFetch."]))
        self.assertIn("*What to do:* Leave `WebFetch` in `permissions.deny` to keep it blocked. You can remove "
                      "rule 2 from `permissions.allow` without lifting the block.", md)

    def test_a_possible_credential_stays_named_when_bash_is_blocked(self):
        report, leads, md = self.scan({"allow": [f"Bash(mysql -p{PRIVATE})"], "deny": ["Bash"]})
        self.assertEqual((report["inspection_gaps"], leads), ([], [
            "Rule 1 in permissions.allow may contain a credential. This file blocks Claude Code from using Bash."]))
