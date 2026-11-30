import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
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
        version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            shutil.copytree(ROOT / "stay_safe", source / "stay_safe", ignore=shutil.ignore_patterns("__pycache__"))
            env = dict(HOME=tmp, TMPDIR=tmp, PATH=os.defpath, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file")
            binaries = root / "bin"
            binaries.mkdir()
            (binaries / "python3").symlink_to(sys.executable)
            env["PATH"] = str(binaries) + os.pathsep + os.environ["PATH"]
            for args in (["init", "-q"], ["add", "stay_safe"], ["-c", "user.name=Test", "-c",
                         "user.email=test@example.invalid", "commit", "-qm", "scanner"], ["tag", "v" + version]):
                subprocess.run(["git", *args], cwd=source, env=env, check=True, timeout=10)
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
