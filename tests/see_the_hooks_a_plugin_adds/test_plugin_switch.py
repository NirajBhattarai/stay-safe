import json

from tests.support import run_home
from tests.see_the_hooks_a_plugin_adds.test_plugin_hooks import BASE, HOOKS, PLUGIN, PluginHookCase

OTHERS = ("Claude Code plugins: `disableAllHooks` turns off plugin hooks, but not a plugin's MCP servers, skills, "
          "agents or monitors, which stay-safe doesn't read.")
ON = {"enabledPlugins": {PLUGIN: True}}


class PluginSwitchTests(PluginHookCase):
    def run_case(self, name, user, project):
        home, folder, _ = self.case(name, hooks={"hooks": HOOKS}, user=user)
        (folder / ".claude").mkdir()
        (folder / ".claude" / "settings.json").write_text(json.dumps(project), encoding="utf-8")
        run, report, _ = self.scan(home, folder)
        markdown = run_home(home, "--agent", "claude", "--format", "markdown", cwd=folder).stdout
        notes = [e["observations"] for e in report["catalog"] if e["source"] == "plugin-1"]
        return report, notes, markdown

    def test_disable_all_hooks_decides_whether_plugin_hooks_are_active(self):
        for name, user, project, decider in (
            ("on", {}, {}, None),
            ("user-true", {"disableAllHooks": True}, {}, "settings-1"),
            ("project-true", {}, {"disableAllHooks": True}, "settings-2"),
            ("project-false-wins", {"disableAllHooks": True}, {"disableAllHooks": False}, None),
        ):
            with self.subTest(name=name):
                report, notes, markdown = self.run_case(name, user, project)
                self.assertEqual(len(notes), 4)
                self.assertEqual(bool(report["risks"]), decider is None)
                for entry in notes:
                    self.assertEqual(f"turned off by disableAllHooks in {decider}" in entry, decider is not None)
                self.assertEqual(report["inspection_gaps"].count(OTHERS), 0 if decider is None else 1)
                self.assertEqual("can set it back to `false`" in markdown, decider is not None)
                self.assertEqual("MCP servers, skills, agents or monitors" in markdown, decider is not None)

    def test_the_plugin_switch_in_the_project_file_decides_whether_hooks_are_read(self):
        for name, user, project, read in (("project-off", True, False, False), ("project-on", False, True, True)):
            with self.subTest(name=name):
                report, notes, _ = self.run_case(name, {"enabledPlugins": {PLUGIN: user}},
                                                 {"enabledPlugins": {PLUGIN: project}})
                self.assertEqual(bool(notes), read)
                self.assertEqual(bool(report["risks"]), read)

    def test_an_invalid_disable_all_hooks_is_named_and_leaves_plugin_hooks_active(self):
        report, notes, _ = self.run_case("invalid", {}, {"disableAllHooks": "yes"})
        self.assertTrue(report["risks"])
        self.assertIn("settings-2: disableAllHooks has an invalid boolean; its behavior is unknown.",
                      report["inspection_gaps"])
        self.assertNotIn(OTHERS, report["inspection_gaps"])
