import json
import re

from stay_safe.claude import PLUGIN_FILES
from tests.support import ROOT
from tests.see_the_hooks_a_plugin_adds.test_plugin_hooks import HOOKS, LABEL, PluginHookCase

PARTS = ("Claude Code plugins: stay-safe looks only at the hooks of " + LABEL + ". It didn't read that plugin's MCP "
         "servers, skills, agents, monitors, commands or output styles.")
FILES = ("plugins/installed_plugins.json", "hooks/hooks.json", ".claude-plugin/plugin.json")


class PluginTextTests(PluginHookCase):
    def test_each_plugin_that_is_on_says_which_parts_stay_safe_did_not_read(self):
        for name, hooks in (("hooks", {"hooks": HOOKS}), ("none", None)):
            with self.subTest(name=name):
                home, folder, _ = self.case(name, hooks=hooks)
                run, report, _ = self.scan(home, folder)
                self.assertEqual(report["inspection_gaps"].count(PARTS), 1)
                self.assertNotIn("other settings", " ".join(report["inspection_gaps"]))
        home, folder, _ = self.case("off", user={"enabledPlugins": {"convex@seed-market": False}})
        self.assertEqual(self.scan(home, folder)[1]["inspection_gaps"], [])

    def test_the_meanings_table_and_the_list_of_plugin_files_match(self):
        meanings = (ROOT / "harnesses" / "claude-code.md").read_text(encoding="utf-8")
        cells = [line.split("|")[1] for line in meanings.splitlines() if line.startswith("| ")]
        named = {name for cell in cells for name in re.findall(r"`([^`]+\.json)`", cell)
                 if name.startswith(("plugins/", "hooks/", ".claude-plugin/"))}
        self.assertEqual(named, set(FILES))
        self.assertEqual(set(PLUGIN_FILES), set(FILES))
        usage = (ROOT / "docs" / "usage.md").read_text(encoding="utf-8")
        for name in FILES:
            self.assertIn(f"`{name}`", usage)
        self.assertNotIn("plugin contents are outside discovery", usage)
