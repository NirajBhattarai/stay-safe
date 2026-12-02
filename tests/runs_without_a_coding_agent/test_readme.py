import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from stay_safe import toml
import unittest
import zipfile

from tests.support import ROOT, finding_items

SAMPLE = ROOT / "tests" / "runs_without_a_coding_agent" / "sample.toml"
COMMIT_LINK = re.compile(r"https://github\.com/chalkbadger/stay-safe/blob/(?:[0-9a-f]{40}|v[0-9]+\.[0-9]+\.[0-9]+)/")


def first_quote(text):
    quote, started = [], False
    for line in text.splitlines():
        if line.startswith(">"):
            started = True
            quote.append(line[2:] if line.startswith("> ") else line[1:])
        elif started:
            break
    return "\n".join(quote)


class ReadmeTests(unittest.TestCase):
    def test_git_and_zip_quickstarts_report_the_hook_in_my_project(self):
        readme = (ROOT / "README.md").read_text()
        usage = (ROOT / "docs/usage.md").read_text()
        blocks = re.findall(r"^```sh\n(.*?)^```$", readme + "\n" + usage, re.M | re.S)
        clone, = [block for block in blocks if "git clone " in block]
        zip_section = usage.split("### Without Git", 1)[1].split("\n##", 1)[0]
        archive_command, = re.findall(r"^```sh\n(.*?)^```$", zip_section, re.M | re.S)
        version = toml.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            env = dict(HOME=tmp, TMPDIR=tmp, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file")
            binaries = root / "bin"
            binaries.mkdir()
            (binaries / "python3").symlink_to(sys.executable)
            env["PATH"] = str(binaries) + os.pathsep + os.environ["PATH"]
            subprocess.run(["git", "clone", "-q", "--no-tags", "--local", str(ROOT), str(source)],
                           env=env, check=True, timeout=30)
            subprocess.run(["git", "tag", "v" + version], cwd=source, env=env, check=True, timeout=10)
            subprocess.run(["git", "config", "--global", f"url.{source.as_uri()}.insteadOf",
                            "https://github.com/chalkbadger/stay-safe.git"], env=env, check=True, timeout=10)
            downloads = root / "Downloads"
            downloads.mkdir()
            archive = downloads / "source.zip"
            subprocess.run(["git", "archive", "--format=zip", f"--prefix=stay-safe-{version}/",
                            "-o", str(archive), "v" + version], cwd=source, env=env, check=True, timeout=10)
            with zipfile.ZipFile(archive) as release:
                release.extractall(downloads)
            project = root / "my project"
            (project / ".claude").mkdir(parents=True)
            hook = {"type": "command", "command": "true"}
            (project / ".claude/settings.json").write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [hook]}]}}))
            for route, command in (("Git", clone), ("ZIP", archive_command)):
                with self.subTest(route=route):
                    run = subprocess.run(["sh", "-ec", command], cwd=project, env=env,
                                         text=True, capture_output=True, timeout=30)
                    self.assertIn("stay-safe read your Claude Code settings (`.claude/settings.json`)", run.stdout)
                    self.assertIn("hook 1 of matcher group 1 under `hooks.SessionStart`", run.stdout)
                    self.assertEqual(run.returncode, 0, run.stderr)

    def test_cloud_quickstart_distinguishes_stopped_setup_from_scanner_status(self):
        usage = (ROOT / "docs/usage.md").read_text()
        section = usage.split("## Claude Code Cloud\n", 1)[1].split("\n## ", 1)[0]
        request = section.split("```text\n", 1)[1].split("```", 1)[0]
        links = [line for line in request.splitlines() if COMMIT_LINK.match(line)]
        self.assertEqual(len(links), 1, "The message should link to the pinned instructions")
        prompt = (ROOT / COMMIT_LINK.sub("", links[0], count=1)).read_text()
        command = prompt[prompt.index("stop_scan()"):prompt.index("\n\nShow the scanner")]
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        command, count = re.subn(r"^revision=(?:[0-9a-f]{40}|v[0-9]+\.[0-9]+\.[0-9]+)$", "revision=" + head,
                                 command, flags=re.M)
        self.assertEqual(count, 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bins = root / "bin"
            bins.mkdir()
            (bins / "python3").symlink_to(sys.executable)
            env = {"HOME": tmp, "TMPDIR": tmp, "PATH": str(bins) + os.pathsep + os.environ["PATH"],
                   "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file", "CLAUDE_CODE_REMOTE": "true"}
            project = root / "connected repo"
            project.mkdir()
            def scan():
                return subprocess.run(["sh", "-c", command], cwd=project, env=env, timeout=30,
                                      text=True, capture_output=True)
            missing = scan()
            self.assertEqual((missing.returncode, missing.stdout), (1, ""))
            self.assertIn("No scan ran. Reconnect", missing.stderr)
            subprocess.run(["git", "init", "-q"], cwd=project, env=env, check=True)
            env["TMPDIR"] = str(project)
            inside = scan()
            self.assertEqual((inside.returncode, inside.stdout), (1, ""))
            self.assertIn("outside the checkout", inside.stderr)
            self.assertEqual(sorted(path.name for path in project.iterdir()), [".git"])
            env["TMPDIR"] = tmp
            blocked = scan()
            self.assertEqual((blocked.returncode, blocked.stdout), (1, ""))
            self.assertIn("No scan ran. The pinned scanner is unavailable", blocked.stderr)
            subprocess.run(["git", "config", "--global", f"url.{ROOT.as_uri()}.insteadOf",
                            "https://github.com/chalkbadger/stay-safe.git"], env=env, check=True)
            (project / ".claude").mkdir()
            settings = project / ".claude/settings.json"
            settings.write_text('{"permissions":{"allow":["WebFetch"]}}')
            good = scan()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertIn("WebFetch allow rule", good.stdout)
            settings.write_text('{"permissions":{"allow":23}}')
            gap = scan()
            self.assertEqual(gap.returncode, 2, gap.stderr)
            self.assertIn("It isn't a list", gap.stdout)
            self.assertIn("Inspection incomplete (exit 2)", gap.stderr)

    def test_readme_excerpt_and_full_example_match_the_printed_finding(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("(tests/runs_without_a_coding_agent/sample.toml)", readme)
        run = subprocess.run([sys.executable, "-B", "-m", "stay_safe", "--config", str(SAMPLE)], cwd=ROOT, env={},
                             text=True, capture_output=True, timeout=10)
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        self.assertIn("(docs/report.md#example-finding)", readme)
        guide = (ROOT / "docs" / "report.md").read_text(encoding="utf-8")
        _, heading, example = guide.partition("\n## Example finding\n")
        self.assertTrue(heading)
        full = COMMIT_LINK.sub("<commit>/", first_quote(example))
        self.assertEqual([full], [COMMIT_LINK.sub("<commit>/", item) for item in finding_items(run.stdout)])
        excerpt = COMMIT_LINK.sub("<commit>/", first_quote(readme))
        self.assertEqual(excerpt, "\n\n".join(full.split("\n\n")[:2]))
