import json

from stay_safe import claude_report
from stay_safe.report import inspect, render
from tests.support import ConfigCase, finding_items, section


BASE = 'approval_policy="on-request"\nsandbox_mode="read-only"\n[features]\napps=false\n[shell_environment_policy]\ninherit="core"\n'
SERVER = '[mcp_servers.node_repl]\ncommand="{}"\nargs=["private-argument"]\n'
BUNDLE = '/Applications/Codex.app/Contents/Resources/private-program'
NOTIFY = 'notify=["/private/notification-helper"]\n'


class KeepOrChangeTests(ConfigCase):
    def codex(self, text, **options):
        return inspect([self.config(text)], **options)

    def test_helper_location_does_not_identify_its_purpose_or_publisher(self):
        for path, inside in ((BUNDLE, True), ('/private/other-program', False),
                             ('/Applications/Codex.app-copy/Contents/private-program', False),
                             ('/Applications/Codex.app/Contents/../../private-program', False)):
            with self.subTest(path=path):
                report = self.codex(BASE + SERVER.format(path))
                program = next(block for block in finding_items(render(report)) if 'configured_program' in block)
                self.assertEqual("configured path points inside the Codex app bundle" in program, inside)
                self.assertIn("which feature uses", program)
                self.assertIn("without running", program)
                self.assertNotIn("JavaScript", program)
                for fmt in ('markdown', 'plain', 'html', 'json', 'sarif'):
                    output = render(report, fmt)
                    for private in (path, 'private-program', 'private-argument', 'other-program'):
                        self.assertNotIn(private, output)

    def test_removing_the_notification_or_disabling_the_server_affects_only_that_helper(self):
        for notify, server, expected in (
                (NOTIFY, '', {'notify', 'mcp_servers.node_repl'}),
                ('', '', {'mcp_servers.node_repl'}),
                (NOTIFY, 'enabled=false\n', {'notify'}),
                ('', 'enabled=false\n', set())):
            report = self.codex(notify + BASE + SERVER.format(BUNDLE) + server)
            actual = [(r['rule'], r['entry'].split(':')[1]) for r in report['risks']]
            self.assertCountEqual(actual, [(rule, key) for key in expected for rule in (
                ('configured_program', 'self_described_tools') if key.startswith('mcp') else ('configured_program',))])
            blocks = finding_items(render(report)) if actual else []
            for key, phrases in [('notify', ('messages', 'last reply', 'alert')),
                                 ('mcp_servers.node_repl', ('tools from this server',))]:
                if key in expected:
                    block = next(b for b in blocks if 'configured_program' in b and ('config-1:' + key + '`') in b)
                    for phrase in phrases:
                        self.assertIn(phrase, block)

    def test_removing_one_of_two_overlapping_saved_approvals_leaves_the_other_finding(self):
        broad = 'prefix_rule(pattern=["git"], decision="allow")\n'
        narrow = 'prefix_rule(pattern=["git","status"], decision="allow")\n'
        for rules, count in ((broad+narrow, 2), (narrow, 1), ('', 0)):
            report = self.codex(BASE, rules_path=self.config(rules, 'default.rules'))
            self.assertEqual(len(report['risks']), count)
            if count:
                for block in finding_items(render(report)):
                    self.assertIn("another rule can still allow", block)
                    self.assertIn("outside the sandbox", block)

    def test_moving_a_bearer_token_protects_future_copies_without_revoking_it(self):
        table = BASE + '[mcp_servers.docs]\nurl="https://example.invalid"\ndefault_tools_approval_mode="prompt"\n'
        for field, found in [('http_headers={Authorization="Bearer private-token"}', True),
                             ('bearer_token_env_var="EXAMPLE_TOKEN"', False)]:
            report = self.codex(table+field, check_header_credentials=True)
            self.assertEqual([r['rule'] for r in report['risks']], ['inline_bearer_token'] if found else [])
            if found:
                block, = finding_items(render(report))
                for phrase in ('Future copies', 'does not revoke', 'earlier copies'):
                    self.assertIn(phrase, block)
                self.assertNotIn('private-token', render(report))

    def test_claude_allow_edits_withdraw_only_the_chosen_bash_or_fetch_allowance(self):
        rules = ['Bash', 'Bash(git status)', 'WebFetch(domain:*)', 'WebFetch(domain:example.invalid)']
        for allow in (rules, rules[1:], rules[1:2] + rules[3:]):
            config = self.config(json.dumps({'permissions': {'defaultMode':'default', 'allow':allow}}),'settings.json')
            report = claude_report.inspect([config])
            self.assertEqual(len(report['risks']),len(allow))
            blocks = section(render(report), 'Claude Code findings').split('\n\n---\n\n')
            for block in blocks:
                self.assertIn("other rules", block)
                self.assertIn("without asking", block)
                self.assertNotIn("example.invalid", block)

    def test_http_header_helper_advice_distinguishes_authentication_from_disabling_tools(self):
        server = BASE + '[mcp_servers.docs]\nurl="https://example.invalid"\ndefault_tools_approval_mode="prompt"\n'
        before = self.codex(server + 'http_headers_helper="private-helper"\n')
        after = self.codex(server)
        self.assertEqual([r['rule'] for r in before['risks']], ['configured_program'])
        self.assertEqual(after['risks'], [])
        block, = finding_items(render(before))
        for phrase in ('headers', 'may stop authenticating', 'tools'):
            self.assertIn(phrase, block)
        self.assertNotIn('private-helper', block)
