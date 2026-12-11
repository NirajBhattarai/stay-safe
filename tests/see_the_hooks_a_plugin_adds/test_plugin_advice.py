import json

from tests.support import run_home
from tests.see_the_hooks_a_plugin_adds.test_plugin_hooks import BASE, HOOKS, PluginHookCase

SHOWN = "convex@seed-market"
HIDDEN = "seed-private@seed-private@seed-market"
KEEP = "Keep this plugin on if you trust what its hooks do. To stop them, "
COSTS = (" Setting it to `false` turns off the whole plugin, including its skills, commands and agents, not only its "
         "hooks. `.claude/settings.local.json`, managed settings and `--settings` can turn it back on.")
SET = 'set `"convex@seed-market": false` under `enabledPlugins` in `{}` using a text editor.'
FIND = "find the plugin under `enabledPlugins` in `{}` and set it to `false` using a text editor."
TRUST = (" Claude Code runs it from a project's settings in a `claude -p` run, or when you trusted a parent folder "
         "whose trust extends to this folder, without asking you to trust this folder.")


class PluginAdviceTests(PluginHookCase):
    def run_case(self, name, plugin, place):
        settings = {"enabledPlugins": {plugin: True}}
        user = settings if place == "user" else {"enabledPlugins": {}}
        home, folder, install = self.case(name, hooks={"hooks": {"PreToolUse": HOOKS["PreToolUse"]}}, user=user)
        record = home / ".claude" / "plugins" / "installed_plugins.json"
        record.write_text(json.dumps({"plugins": {plugin: [{"scope": "user", "installPath": str(install)}]}}),
                          encoding="utf-8")
        if place == "project":
            (folder / ".claude").mkdir()
            (folder / ".claude" / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        run, report, _ = self.scan(home, folder)
        markdown = run_home(home, "--agent", "claude", "--format", "markdown", cwd=folder).stdout
        risk, = report["risks"]
        return risk, markdown

    def test_the_advice_names_the_file_the_edit_and_what_turning_the_plugin_off_costs(self):
        for plugin, edit in ((SHOWN, SET), (HIDDEN, FIND)):
            for place, file in (("user", "~/.claude/settings.json"), ("project", ".claude/settings.json")):
                with self.subTest(plugin=plugin, place=place):
                    risk, markdown = self.run_case(f"{len(plugin)}-{place}", plugin, place)
                    advice = KEEP + edit.format(file) + COSTS
                    self.assertEqual(risk["advice"], advice)
                    self.assertIn(f"*What to do:* {advice}", markdown)
                    self.assertEqual(risk["explanation"].endswith(TRUST), place == "project")
                    self.assertEqual(TRUST.strip().replace("runs it", "runs this hook") in markdown, place == "project")
                    self.assertNotIn("ask Claude Code", markdown)
                    self.assertNotIn("seed-private", markdown + json.dumps(risk))
