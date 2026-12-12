import json
import re

from tests.support import ROOT
from tests.see_the_hooks_a_plugin_adds.test_plugin_hooks import HOOKS, LABEL, PLUGIN, PluginHookCase

SWITCHES = "settings-1: Plugins your settings turn on can add hooks, MCP servers and other components."
OTHER = "other@seed-market"
HIDDEN = "hidden plugin@seed-market"
FILES = {"plugins/installed_plugins.json", "hooks/hooks.json", ".claude-plugin/plugin.json"}


class PluginTextTests(PluginHookCase):
    def switches(self, home, folder):
        return [gap for gap in self.scan(home, folder)[1]["inspection_gaps"] if gap.startswith(SWITCHES)]

    def two_plugins(self, name, hidden):
        other = HIDDEN if hidden else OTHER
        home, folder, install = self.case(name, user={"enabledPlugins": {PLUGIN: True, other: True}})
        record = home / ".claude" / "plugins" / "installed_plugins.json"
        folders = install.parents[1] / "other" / "1.0.0"
        folders.mkdir(parents=True)
        data = json.loads(record.read_text(encoding="utf-8"))
        data["plugins"][other] = [{"scope": "user", "installPath": str(folders)}]
        record.write_text(json.dumps(data), encoding="utf-8")
        return home, folder

    def test_a_plugin_that_is_on_adds_no_sentence_of_its_own_to_the_report(self):
        for name, hooks in (("hooks", {"hooks": HOOKS}), ("none", None)):
            with self.subTest(name=name):
                home, folder, _ = self.case(name, hooks=hooks)
                run, report, _ = self.scan(home, folder)
                self.assertEqual(len(self.switches(home, folder)), 1)
                self.assertEqual([gap for gap in report["inspection_gaps"] if "reads no more than the hooks" in gap], [])
        for hidden in (False, True):
            with self.subTest(hidden=hidden):
                home, folder = self.two_plugins(f"two-{hidden}", hidden)
                self.assertEqual(len(self.switches(home, folder)), 1)
                gaps = self.scan(home, folder)[1]["inspection_gaps"]
                self.assertEqual([gap for gap in gaps if "reads no more than the hooks" in gap], [])
        home, folder, _ = self.case("off", user={"enabledPlugins": {PLUGIN: False}})
        self.assertEqual(self.scan(home, folder)[1]["inspection_gaps"], [])
        home, folder, _ = self.case("project-off")
        (folder / ".claude").mkdir()
        (folder / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {PLUGIN: False}}),
                                                          encoding="utf-8")
        self.assertEqual(self.switches(home, folder), [])

    def test_the_meanings_table_and_the_list_of_plugin_files_match(self):
        meanings = (ROOT / "harnesses" / "claude-code.md").read_text(encoding="utf-8")
        cells = [line.split("|")[1] for line in meanings.splitlines() if line.startswith("| ")]
        named = {name for cell in cells for name in re.findall(r"`([^`]+\.json)`", cell)
                 if name.startswith(("plugins/", "hooks/", ".claude-plugin/"))}
        self.assertEqual(named, FILES)
        usage = (ROOT / "docs" / "usage.md").read_text(encoding="utf-8")
        listed = re.search(r"When a settings file turns a plugin on, discovery also reads (.*?`)\. ", usage)
        self.assertIsNotNone(listed)
        self.assertEqual(set(re.findall(r"`([^`]+)`", listed.group(1))), FILES)
        self.assertNotIn("plugin contents are outside discovery", usage)
