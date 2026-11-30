import json

from tests.support import ConfigCase, agent_home, run_home

WAITS = "stay-safe can't tell whether Claude Code waits for it"
UNKNOWN_MATCH = "match unknown"
APPROVES = "can approve or change tool calls"


class ClaudeHookFieldTests(ConfigCase):
    def run_hooks(self, name, hooks):
        root = self.root / name
        root.mkdir()
        home = agent_home(root, claude=json.dumps({"permissions": {"defaultMode": "default"}, "hooks": hooks}))
        run = run_home(home, "--format", "json", cwd=root)
        return run, json.loads(run.stdout)

    def command(self, **fields):
        return {"type": "command", "command": "seed-command", **fields}

    def notes(self, report):
        return [note for entry in report["catalog"] if entry["name"].startswith("hooks")
                for note in entry["observations"]]

    def gaps(self, report):
        return [gap for gap in report["inspection_gaps"] if "under hooks." in gap]

    def test_each_malformed_field_gives_one_gap_naming_the_field_event_group_and_hook(self):
        cases = {("timeout", "forever"): "is not a number of seconds.",
                 ("timeout", True): "is not a number of seconds.",
                 ("async", "true"): "is not true or false",
                 ("asyncRewake", 1): "is not true or false",
                 ("onFailure", "blockish"): 'is not "continue" or "block".'}
        for (field, value), reason in cases.items():
            with self.subTest(field=field, value=value):
                run, report = self.run_hooks(f"{field}-{value}", {
                    "PreToolUse": [{"hooks": [self.command(), self.command(**{field: value})]}]})
                gaps = self.gaps(report)
                self.assertEqual(len(gaps), 1)
                self.assertIn(f"{field} under hooks.PreToolUse in matcher group 1, hook 2 {reason}", gaps[0])
                self.assertEqual(run.returncode, 2)
                self.assertEqual([risk["rule"] for risk in report["risks"]], ["configured_program"])
                self.assertNotIn("seed", run.stdout)

    def test_valid_field_values_give_no_gap(self):
        hook = self.command(timeout=30, **{"async": False, "asyncRewake": False, "onFailure": "block"})
        run, report = self.run_hooks("valid", {"PreToolUse": [{"matcher": "Bash", "hooks": [
            hook, {"type": "http", "url": "https://seed.example/x", "timeout": 1.5, "onFailure": "continue"},
            {"type": "mcp_tool", "server": "seed-server", "tool": "seed-tool", "onFailure": "block"}]}]})
        self.assertEqual(self.gaps(report), [])

    def test_a_malformed_failure_setting_on_an_mcp_tool_hook_is_named(self):
        run, report = self.run_hooks("mcp", {"PostToolUse": [{"hooks": [
            {"type": "mcp_tool", "server": "seed-server", "tool": "seed-tool", "onFailure": 3}]}]})
        self.assertEqual(len(self.gaps(report)), 1)
        self.assertIn("onFailure under hooks.PostToolUse in matcher group 1, hook 1", self.gaps(report)[0])

    def test_fields_a_hook_type_does_not_document_are_not_checked_on_it(self):
        run, report = self.run_hooks("undocumented", {"PreToolUse": [{"hooks": [
            {"type": "http", "url": "https://seed.example/x", "async": "true", "asyncRewake": "x"},
            {"type": "prompt", "prompt": "seed", "onFailure": "blockish"}]}]})
        self.assertEqual(self.gaps(report), [])

    def test_a_malformed_async_hook_keeps_its_finding_and_drops_the_decision_claim(self):
        run, report = self.run_hooks("async", {"PreToolUse": [{"hooks": [self.command(**{"async": "true"})]}]})
        self.assertEqual([risk["rule"] for risk in report["risks"]], ["configured_program"])
        explanation = report["risks"][0]["explanation"]
        self.assertIn("configures a command, and stay-safe can't determine whether Claude Code waits for it",
                      explanation)
        self.assertNotIn("approve", explanation)
        self.assertIn(WAITS, " ".join(self.notes(report)))
        self.assertNotIn(APPROVES, " ".join(self.notes(report)))

    def test_two_malformed_hooks_share_one_gap_and_the_valid_sibling_keeps_its_claim(self):
        run, report = self.run_hooks("repeat", {"PreToolUse": [{"hooks": [
            self.command(**{"async": "true"}), self.command(**{"async": "true"}), self.command()]}]})
        gaps = self.gaps(report)
        self.assertEqual(len(gaps), 1)
        self.assertIn("async under hooks.PreToolUse in matcher group 1, hooks 1 and 2 is not true or false", gaps[0])
        notes = [note for note in self.notes(report) if note.startswith("PreToolUse")]
        self.assertEqual([WAITS in note for note in notes], [True, True, False])
        self.assertEqual([APPROVES in note for note in notes], [False, False, True])
        self.assertIn("The `PreToolUse` hook at matcher group 1, hook 3 can also approve", report["risks"][0]["explanation"])
        self.assertNotIn("hook 1 can also approve", report["risks"][0]["explanation"])

    def test_a_malformed_matcher_marks_each_child_match_unknown(self):
        hooks = [self.command(), {"type": "http", "url": "https://seed.example/x"}]
        run, report = self.run_hooks("matcher", {
            "PreToolUse": [{"matcher": {"tool": "Bash"}, "hooks": hooks}, {"matcher": "Bash", "hooks": [self.command()]}]})
        gaps = self.gaps(report)
        self.assertEqual(len(gaps), 1)
        self.assertIn("matcher under hooks.PreToolUse in matcher group 1 is not text", gaps[0])
        self.assertEqual(sorted(risk["rule"] for risk in report["risks"]), ["configured_program", "network_access"])
        for risk in report["risks"]:
            self.assertIn(UNKNOWN_MATCH, risk["explanation"])
        notes = [note for note in self.notes(report) if note.startswith("PreToolUse")]
        self.assertEqual([UNKNOWN_MATCH in note for note in notes], [True, False, True])
        self.assertNotIn("seed", run.stdout)

    def test_markdown_tells_the_reader_which_hooks_to_repair(self):
        root = self.root / "markdown"
        root.mkdir()
        hooks = {"PreToolUse": [{"hooks": [self.command(**{"async": "true"}), self.command(**{"async": "true"})]}]}
        home = agent_home(root, claude=json.dumps({"permissions": {"defaultMode": "default"}, "hooks": hooks}))
        markdown = run_home(home, cwd=root).stdout
        self.assertIn("**Not checked: `async`.** `async` in `hooks.PreToolUse`, matcher group 1, hooks 1 and 2 is not "
                      "true or false", markdown)
        self.assertIn("Set `async` to `true` or `false`, or remove it. Use a text editor.", markdown)
        self.assertNotIn("seed", markdown)
