import json

from tests.support import ConfigCase, run_home, section


class CommandHookFailure(ConfigCase):
    def scan(self, handlers, event="PreToolUse", **other):
        path = self.config(json.dumps({"permissions": {"defaultMode": "default"}, **other,
                                       "hooks": {event: [{"hooks": [{"type": "command", "command": "private-guard",
                                                                     **fields} for fields in handlers]}]}}), "test.json")
        run = run_home(self.root, "--agent", "claude", "--config", str(path))
        self.assertNotIn("private-guard", run.stdout + run.stderr)
        return run

    def test_each_command_hook_explains_its_own_failure_policy(self):
        run = self.scan([{}, {"onFailure": "block"}, {"onFailure": "continue"}])
        self.assertEqual(run.returncode, 0, run.stderr)
        parts = [p for p in section(run.stdout, "Claude Code findings").split("\n\n")
                 if p.startswith("**Hook ") and "before Claude uses a tool." in p]
        self.assertEqual(len(parts), 3)
        omitted, blocked, continued = parts
        self.assertIn("usually continues", omitted)
        self.assertIn("Windows", omitted)
        self.assertIn('"onFailure": "block"', omitted)
        self.assertIn("blocks the matching call if this hook fails or times out", blocked)
        self.assertNotIn("continues", blocked)
        self.assertIn("continues to its normal permission checks if this hook fails or times out", continued)
        self.assertIn('"onFailure": "block"', continued)
        for part in parts:
            self.assertIn("Code Mode", part)
            self.assertIn("2.1.295", part)

    def test_only_valid_foreground_pretooluse_hooks_get_failure_advice(self):
        for event, fields, other in (("PostToolUse", {}, {}), ("PermissionRequest", {}, {}),
                                     ("PreToolUse", {"async": True}, {}), ("PreToolUse", {"onFailure": "bad"}, {}),
                                     ("PreToolUse", {}, {"disableAllHooks": True})):
            with self.subTest(event=event, fields=fields, other=other):
                run = self.scan([fields], event, **other)
                self.assertNotIn("if this hook fails or times out", run.stdout)
                self.assertNotIn("usually continues", run.stdout)
