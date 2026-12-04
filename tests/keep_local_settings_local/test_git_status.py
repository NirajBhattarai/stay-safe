import json
import os
import subprocess
import unittest

from tests.support import ConfigCase, INCOMPLETE, agent_home, run_home


LOCAL = ".claude/settings.local.json"
TRACKED = "Git tracks this file"
ELIGIBLE = "git add ."
IGNORED = "Git ignores this untracked file"
UNKNOWN = "could not check"


@unittest.skipIf(os.name == "nt", "repository discovery uses the starting folder on Windows")
class GitStatusTests(ConfigCase):
    def setUp(self):
        super().setUp()
        self.home = agent_home(self.root, claude='{"permissions":{"defaultMode":"default"}}')
        self.repo = self.home / "private-repository"
        self.repo.mkdir()
        self.git(self.repo, "init", "-q")
        self.local(self.repo)

    def local(self, folder):
        (folder / ".claude").mkdir()
        (folder / LOCAL).write_text("PRIVATE-CONTENTS\n")

    def git(self, folder, *args, check=True):
        return subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid", *args],
                              cwd=folder, env={"HOME": str(self.home), "PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1"},
                              capture_output=True, check=check, timeout=10).returncode

    def gaps(self, cwd):
        run = run_home(self.home, "--agent", "claude", "--format", "json", cwd=cwd, GIT_CONFIG_NOSYSTEM="1")
        self.assertEqual((run.returncode, run.stderr), (2, INCOMPLETE))
        self.assertNotIn("PRIVATE-", run.stdout)
        self.assertNotIn(str(self.home), run.stdout)
        result = json.loads(run.stdout)
        self.assertEqual(result["risks"], [])
        return result["inspection_gaps"]

    def compare(self, folder, gap, status):
        self.assertIn("was not inspected", gap)
        self.assertEqual(self.git(folder, "ls-files", "--error-unmatch", "--", LOCAL, check=False), int(status != TRACKED))
        if status != TRACKED:
            self.assertEqual(self.git(folder, "check-ignore", "-q", "--", LOCAL, check=False), int(status != IGNORED))
        self.assertIn(status, gap)
        if status == TRACKED:
            self.assertIn("keep your copy", gap)
        elif status == ELIGIBLE:
            self.assertIn("before staging", gap)
        else:
            self.assertIn("No change", gap)

    def test_ignore_before_staging_and_ignore_after_staging(self):
        ignore = self.repo / ".gitignore"
        for text, status in (("", ELIGIBLE), (LOCAL, IGNORED), ("", ELIGIBLE)):
            ignore.write_text(text + "\n")
            self.compare(self.repo, self.gaps(self.repo)[0], status)
        self.git(self.repo, "add", "--", LOCAL)
        ignore.write_text(LOCAL + "\n")
        self.compare(self.repo, self.gaps(self.repo)[0], TRACKED)

    def test_global_repository_and_nearer_rules_follow_git(self):
        global_dir = self.home / ".config/git"
        global_dir.mkdir(parents=True)
        (global_dir / "ignore").write_text("settings.local.json\n# PRIVATE-PATTERN\n")
        self.compare(self.repo, self.gaps(self.repo)[0], IGNORED)
        info = self.repo / ".git/info/exclude"
        info.write_text("!settings.local.json\n")
        self.compare(self.repo, self.gaps(self.repo)[0], ELIGIBLE)
        (self.repo / ".gitignore").write_text("/.claude/*.json\n")
        self.compare(self.repo, self.gaps(self.repo)[0], IGNORED)
        (self.repo / ".claude/.gitignore").write_text("!settings.local.json\n")
        self.compare(self.repo, self.gaps(self.repo)[0], ELIGIBLE)
        (self.repo / ".gitignore").write_text("/.claude/\n")
        self.compare(self.repo, self.gaps(self.repo)[0], IGNORED)

    def test_separate_starting_folder_and_repository_root(self):
        sub = self.repo / "private-subfolder"
        sub.mkdir()
        self.local(sub)
        self.git(self.repo, "add", "--", LOCAL)
        (sub / ".gitignore").write_text(LOCAL + "\n")
        gaps = self.gaps(sub)
        self.assertEqual(len(gaps), 2)
        self.compare(sub, next(g for g in gaps if "starting folder" in g), IGNORED)
        self.compare(self.repo, next(g for g in gaps if "repository root" in g), TRACKED)

    def test_linked_and_main_checkouts_have_separate_indexes(self):
        self.git(self.repo, "commit", "--allow-empty", "-qm", "fixture")
        wt = self.home / "private-worktree"
        self.git(self.repo, "worktree", "add", "--detach", str(wt))
        self.local(wt)
        self.git(wt, "add", "--", LOCAL)
        gaps = self.gaps(wt)
        self.assertEqual(len(gaps), 2)
        self.compare(wt, next(g for g in gaps if "starting folder" in g), TRACKED)
        self.compare(self.repo, next(g for g in gaps if "main checkout" in g), ELIGIBLE)

    def test_unknown_index_and_ignore_information_give_read_only_checks(self):
        (self.repo / ".gitignore").symlink_to(self.repo / LOCAL)
        gap, = self.gaps(self.repo)
        self.assertIn("Git does not track this file", gap)
        self.assertIn(UNKNOWN, gap)
        self.assertIn("git check-ignore", gap)
        (self.repo / ".git/index").write_bytes(b"invalid")
        gap, = self.gaps(self.repo)
        self.assertIn("was not inspected", gap)
        self.assertIn(UNKNOWN, gap)
        self.assertIn("git ls-files", gap)
        self.assertNotIn("Git does not track", gap)
