import json

from tests.support import INCOMPLETE, ConfigCase, agent_home, run_home


def read_file(*args, **kwargs):
    from stay_safe import claude
    return claude.read_file(*args, **kwargs)


ALLOW = ["Bash", "Bash(*)", "Bash(git push:*)", "Bash(seed-private-command --token sk-seed)",
         "WebFetch", "WebFetch(domain:seed-private-host.example)"]


class ClaudeSettingsTests(ConfigCase):
    def test_read_summary_counts_parsed_files_even_when_all_fields_are_invalid(self):
        home = agent_home(self.root)
        broken_fields = self.config('{"permissions":{"defaultMode":"unknown"},"sandbox":null}', "fields.json")
        bad_json = self.config("{", "syntax.json")
        good = self.config('{"permissions":{"defaultMode":"default"}}', "valid.json")
        for paths, expected in (
            ([broken_fields], "stay-safe read your Claude Code settings (`settings-1`)."),
            ([bad_json], "stay-safe read no Claude Code settings file."),
            ([bad_json, broken_fields, good], "stay-safe read your Claude Code settings (`settings-2`, `settings-3`)."),
        ):
            with self.subTest(paths=paths):
                args = [arg for path in paths for arg in ("--config", str(path))]
                run = run_home(home, "--agent", "claude", *args)
                self.assertEqual(run.returncode, 2, run.stderr)
                self.assertIn(expected, run.stdout)
                if broken_fields in paths:
                    self.assertIn("**Not checked: `permissions.defaultMode`.**", run.stdout)
                    self.assertIn("**Not checked: `sandbox`.**", run.stdout)

    def read(self, settings, discovered=False):
        path = self.config(json.dumps(settings) if not isinstance(settings, str) else settings, "settings.json")
        return read_file(path, "settings-1", discovered=discovered)

    def catalog(self, entries):
        return {entry["name"]: (entry["observations"], {k for k, v in entry["facts"].items() if v}) for entry in entries}

    def test_each_permission_mode_is_listed_and_only_bypass_runs_without_asking(self):
        for mode in ("default", "manual", "acceptEdits", "plan", "dontAsk", "bypassPermissions", "auto"):
            with self.subTest(mode=mode):
                entries, gaps = self.read({"permissions": {"defaultMode": mode}, "sandbox": {"enabled": False}})
                facts = {"commands_without_prompts"} if mode == "bypassPermissions" else set()
                self.assertEqual(self.catalog(entries)["permissions.defaultMode"], ([mode], facts))
                self.assertEqual(gaps, ["settings-1: permissions.defaultMode is auto. Claude Code ignores auto in project "
                                        "and project-local settings. Where auto applies, the classifier's decisions "
                                        "are not assessed."]
                                 if mode == "auto" else [])

    def test_absent_and_invalid_modes_are_gaps_not_guesses(self):
        absent = ("settings-1: permissions.defaultMode is absent; Claude Code's built-in mode depends on how it "
                  "starts and its version, so it was not inferred.")
        invalid = "settings-1: permissions.defaultMode is unsupported or invalid; its value was withheld."
        for settings, gap in (({}, absent), ({"permissions": {}}, absent),
                              ({"permissions": {"defaultMode": "yolo"}}, invalid),
                              ({"permissions": {"defaultMode": True}}, invalid),
                              ({"permissions": {"defaultMode": None}}, invalid)):
            with self.subTest(settings=settings):
                entries, gaps = self.read(settings)
                self.assertNotIn("permissions.defaultMode", self.catalog(entries))
                self.assertEqual(gaps, [gap])

    def test_allow_rules_for_shell_commands_and_web_fetches(self):
        entries, gaps = self.read({"permissions": {"defaultMode": "default", "allow": ALLOW + ["Read(./src/**)"]},
                                   "sandbox": {"enabled": False}})
        catalog = self.catalog(entries)
        self.assertEqual([catalog[f"permissions.allow.{n}"] for n in range(1, 7)], [
            (["tool: Bash", "broad: every command"], {"saved_approval"}),
            (["tool: Bash", "broad: every command"], {"saved_approval"}),
            (["tool: Bash", "program: git"], {"saved_approval"}),
            (["tool: Bash"], {"saved_approval"}),
            (["tool: WebFetch", "every address"], {"network_access"}),
            (["tool: WebFetch", "addresses withheld"], {"network_access"}),
        ])
        self.assertNotIn("permissions.allow.7", catalog)
        self.assertEqual(catalog["sandbox.enabled"], (["false"], set()))
        self.assertEqual(gaps, ["settings-1: permissions.allow contains rules for tools outside reader coverage; "
                                "they were not evaluated."])

    def test_ask_and_deny_rules_and_uncovered_settings_are_gaps(self):
        entries, gaps = self.read({"permissions": {"defaultMode": "plan", "allow": ["Bash"], "deny": ["Bash(rm *)"],
                                                   "additionalDirectories": ["/seed-private-path"]},
                                   "hooks": {"PreToolUse": []}, "env": {"TOKEN": "seed-secret"},
                                   "seed-private-key": 1, "theme": "dark", "model": "opus"})
        self.assertEqual(self.catalog(entries)["sandbox.enabled"], (["false (default)"], set()))
        self.assertEqual(gaps, sorted([
            "settings-1: permissions contains fields outside reader coverage; their values were withheld.",
            "settings-1: permissions.deny contains rules that can take precedence over allow. Their matches were not checked.",
            "settings-1: Settings outside reader coverage were not evaluated: env and other fields whose "
            "names were withheld.",
        ]))
        self.assertNotIn("seed-", json.dumps([entries, gaps]))

    def test_unreadable_files_give_a_gap_and_no_entries(self):
        bad = ("settings-1: Settings file is missing, unreadable, a symlink, or not a JSON object; "
               "raw errors were withheld.")
        for text in ("{not json", "[]", '"text"'):
            with self.subTest(text=text):
                self.assertEqual(self.read(text), ([], [bad]))
        template = '{"permissions":{"defaultMode":"default","allow":["Bash"]},"cleanupPeriodDays":%s}'
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                self.assertEqual(self.read(template % token), ([], [bad]))
        self.assertEqual(self.read('{"permissions":{"allow":[NaN]}}'), ([], [bad]))
        entries, gaps = self.read(template % "30")
        self.assertEqual(gaps, [])
        self.assertIn("permissions.allow.1", self.catalog(entries))
        link = self.root / "link.json"
        link.symlink_to(self.config("{}", "target.json"))
        self.assertEqual(read_file(link, "settings-1"), ([], [bad]))
        self.assertEqual(read_file(self.root / "missing.json", "settings-1"), ([], [bad]))
        entries, gaps = read_file(self.root / "missing.json", "settings-1", discovered=True)
        self.assertEqual(self.catalog(entries)["settings"], (["absent"], set()))


    def test_malformed_permission_lists_and_sandbox_fields_name_the_field(self):
        for group, key, value in (("permissions", "ask", False), ("permissions", "deny", {}),
                                  ("permissions", "ask", [None]), ("sandbox", "enabled", None)):
            with self.subTest(key=key, value=value):
                settings = {"permissions": {"defaultMode": "default"}, "sandbox": {}}
                settings[group][key] = value
                entries, gaps = self.read(settings)
                self.assertEqual(len(gaps), 1)
                self.assertIn(f"{group}.{key}", gaps[0])
                self.assertNotIn(f"{group}.{key}", self.catalog(entries))

    def test_allow_list_reports_non_text_positions_and_keeps_valid_rules(self):
        home = agent_home(self.root)
        malformed = "Rule {} in permissions.allow must be a permission rule written as text."
        repair = "replace each listed rule with a string in the form"
        unsupported = "permissions.allow contains rules for tools outside reader coverage; they were not evaluated."
        for rules, position, diagnosis, markdown in (
            (["Bash(git status)", 7], 1, malformed.format(2), repair),
            (["Bash(git status)", None], 1, malformed.format(2), repair),
            ([{"command": "private-rule-marker"}, "Bash(git status)"], 2, malformed.format(1), repair),
            (["Bash(git status)", "Read(example.txt)"], 1, unsupported, "Rules for tools other than"),
            (["Bash(git status)", "mcp__plugin_my-plugin_database-tools__*"],
             1, unsupported, "Rules for tools other than"),
        ):
            with self.subTest(rules=rules):
                path = self.config(json.dumps({"permissions": {"defaultMode": "default", "allow": rules}}))
                args = ("--agent", "claude", "--config", str(path), "--format")
                data = run_home(home, *args, "json")
                rendered = run_home(home, *args, "markdown")
                for run in (data, rendered):
                    self.assertEqual((run.returncode, run.stderr), (2, INCOMPLETE))
                    self.assertNotIn("private-rule-marker", run.stdout)
                report = json.loads(data.stdout)
                self.assertEqual(report["inspection_gaps"], ["settings-1: " + diagnosis])
                self.assertEqual([(risk["rule"], risk["entry"]) for risk in report["risks"]],
                                 [("saved_approval", f"settings-1:permissions.allow.{position}")])
                self.assertIn(markdown, rendered.stdout)
                self.assertIn("an allow rule for matching Bash commands", rendered.stdout)
                if diagnosis != unsupported:
                    self.assertNotIn("Rules for tools other than", rendered.stdout)

    def test_malformed_allow_rules_have_ordered_positions_and_one_repair_per_file(self):
        home = agent_home(self.root)
        rules = [None, 7, "Bash", "Read(example.txt)", "mcp__github__get_*",
                 "mcp__plugin_my-plugin_database-tools__*", "WebFetch", "Read", "Bash", {}, "  ", "Bash(private-marker"]
        first = self.config(json.dumps({"permissions": {"defaultMode": "default", "allow": rules}}), "first.json")
        second = self.config(json.dumps({"permissions": {"defaultMode": "default", "allow": [False]}}), "second.json")
        args = ("--agent", "claude", "--config", str(first), "--config", str(second), "--format")
        data = run_home(home, *args, "json")
        markdown = run_home(home, *args, "markdown")
        for run in (data, markdown):
            self.assertEqual((run.returncode, run.stderr), (2, INCOMPLETE))
            self.assertNotIn("private-marker", run.stdout)
        report = json.loads(data.stdout)
        text = "must be a permission rule written as text."
        self.assertEqual(report["inspection_gaps"], [
            f"settings-1: Rule 1 in permissions.allow {text}",
            f"settings-1: Rule 2 in permissions.allow {text}",
            f"settings-1: Rule 10 in permissions.allow {text}",
            "settings-1: Rule 11 in permissions.allow cannot be blank.",
            "settings-1: Rule 12 in permissions.allow must use Tool or Tool(specifier).",
            "settings-1: permissions.allow contains rules for tools outside reader coverage; they were not evaluated.",
            f"settings-2: Rule 1 in permissions.allow {text}",
        ])
        self.assertCountEqual([r["entry"] for r in report["risks"]],
                              ["settings-1:permissions.allow.3", "settings-1:permissions.allow.7",
                               "settings-1:permissions.allow.9"])
        ordered = [f"Rules 1, 2 and 10 {text}", "Rule 11 cannot be blank.", "Rule 12 must use Tool or Tool(specifier)."]
        offsets = [markdown.stdout.index(line) for line in ordered]
        self.assertEqual(offsets, sorted(offsets))
        self.assertIn(f"Rule 1 {text}", markdown.stdout)
        self.assertEqual(markdown.stdout.count("replace each listed rule with a string in the form"), 2)

    def test_sandbox_approval_is_version_dependent_only_when_enabled_and_unset(self):
        for value in (None, True, False):
            with self.subTest(value=value):
                sandbox = {"enabled": True}
                if value is not None:
                    sandbox["autoAllowBashIfSandboxed"] = value
                entries, gaps = self.read({"permissions": {"defaultMode": "default"}, "sandbox": sandbox})
                self.assertEqual(self.catalog(entries)["sandbox.enabled"], (["true"], set()))
                if value is None:
                    self.assertEqual(len(gaps), 1)
                    self.assertIn("v2.1.324", gaps[0])
                    self.assertIn("sandbox.autoAllowBashIfSandboxed", gaps[0])
                else:
                    self.assertEqual(gaps, [])
                    self.assertEqual(self.catalog(entries)["sandbox.autoAllowBashIfSandboxed"],
                                     ([str(value).lower()], set()))

    def test_ask_only_rules_name_the_unchecked_list_without_a_finding(self):
        entries, gaps = self.read({"permissions": {"defaultMode": "default", "ask": ["Bash(git status)"]}})
        self.assertFalse(any(any(entry["facts"].values()) for entry in entries))
        self.assertEqual(gaps, ["settings-1: permissions.ask contains rules that can take precedence over allow. "
                                "Their matches were not checked."])
