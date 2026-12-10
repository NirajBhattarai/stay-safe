import json

from tests.support import ConfigCase, run_home, section


CAPABILITY = "can block or change a matching tool call, or approve it without asking you."
INPUT = "Before the tool runs, the hook receives its name and arguments."
CHECK = "To see what this hook is set up to do, check the program named in `command` and any rules it uses."


class PreToolCommandPermission(ConfigCase):
    def report(self, events, *, disabled=False, program="private-program", launcher_args=True):
        args = {"args": ["private-script"]} if launcher_args else {}
        hooks = {event: [{"hooks": [{"type": "command", "command": program, **args,
                                     **fields} for fields in group]} for group in groups]
                 for event, groups in events.items()}
        settings = {"hooks": hooks, "disableAllHooks": disabled, "permissions": {"defaultMode": "default"}}
        path = self.config(json.dumps(settings), "settings.json")
        return run_home(self.root, "--agent", "claude", "--config", str(path))

    def test_one_reviewing_program_sees_arguments_and_can_stop_change_or_approve_the_call(self):
        events = {"PreToolUse": [[{}]], "PostToolUse": [[{}]]}
        for program in ("private-program", "private-other-program"):
            with self.subTest(program=program):
                run = self.report(events, program=program)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn("1 finding, 0 things not checked.", run.stdout)
                overview, details = run.stdout.split("## Claude Code findings", 1)
                title = "Hook 1 in group 1 under `hooks.PreToolUse` " + CAPABILITY
                self.assertIn("[" + title + "](#claude-code-finding-1)", overview)
                finding = details.split("## Claude Code setup", 1)[0]
                self.assertIn("**" + title + "** " + INPUT + " " + CHECK, finding)
                self.assertEqual(finding.count(CAPABILITY), 1)
                edit = finding.split("*Change it,", 1)[1].split("*Check:*", 1)[0]
                self.assertNotIn("approve the tool call", edit)
                self.assertNotIn(INPUT, edit)
                self.assertIn("program reviewing those calls, remove hook 1 from the first group", finding)
                self.assertIn("with `args`, its `args` list too", finding)
                self.assertNotIn("private-", run.stdout + run.stderr)
        after = self.report({"PostToolUse": [[{}]]})
        self.assertNotIn(CAPABILITY, after.stdout)
        self.assertIn("`PostToolUse`", after.stdout)

    def test_a_lone_pretool_command_receives_input_with_or_without_launcher_arguments(self):
        for launcher_args in (False, True):
            with self.subTest(launcher_args=launcher_args):
                run = self.report({"PreToolUse": [[{}]]}, launcher_args=launcher_args)
                finding = section(run.stdout, "Claude Code findings")
                self.assertIn("**Hook 1 " + CAPABILITY + "** " + INPUT + " " + CHECK, finding)
                self.assertIn("remove hook 1 from the first group under `hooks.PreToolUse`", finding)

    def test_two_eligible_pretool_commands_each_receive_the_inputs_for_their_matching_calls(self):
        run = self.report({"PreToolUse": [[{}], [{}]]}, launcher_args=False)
        finding = section(run.stdout, "Claude Code findings")
        self.assertIn("**Two hooks " + CAPABILITY + "** Before the tool runs, each matching hook receives "
                      "its name and arguments. To see what each hook is set up to do", finding)
        self.assertIn("under `hooks.PreToolUse`, matcher group 1, hook 1", finding)
        self.assertIn("under `hooks.PreToolUse`, matcher group 2, hook 1", finding)

    def test_only_matching_foreground_pretool_commands_get_the_permission_explanation(self):
        for fields, disabled in (({"async": True}, False), ({"timeout": -1}, False), ({}, True)):
            with self.subTest(fields=fields, disabled=disabled):
                run = self.report({"PreToolUse": [[fields]]}, disabled=disabled)
                self.assertNotIn(CAPABILITY, run.stdout)
                self.assertNotIn(CHECK, run.stdout)
        filtered = self.report({"PreToolUse": [[{"if": "Bash(private-pattern *)"}]]}, launcher_args=False)
        finding = section(filtered.stdout, "Claude Code findings")
        self.assertIn("**Hook 1 " + CAPABILITY + "** " + INPUT + " " + CHECK, finding)
        self.assertIn("only for tool calls that match its `if` rule", finding)
        self.assertNotIn("private-pattern", filtered.stdout)
        self.assertNotIn(CHECK, self.report({"PermissionRequest": [[{}]]}).stdout)
        mixed = self.report({"PreToolUse": [[{}]], "PermissionRequest": [[{}]]})
        finding = section(mixed.stdout, "Claude Code findings")
        shared = "Two hooks can change a matching tool call or approve it without asking you."
        self.assertIn("[" + shared + "](#claude-code-finding-1)", mixed.stdout.split("## Claude Code findings", 1)[0])
        self.assertIn("**" + shared + "**", finding)
        self.assertIn("`PreToolUse` hook " + CAPABILITY, finding)
        self.assertIn("grant the permission without asking", finding)
        self.assertIn("under `hooks.PreToolUse`, matcher group 1, hook 1", finding)
        self.assertIn("under `hooks.PermissionRequest`, matcher group 1, hook 1", finding)
