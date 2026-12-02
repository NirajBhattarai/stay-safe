import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class ReviewEvidence(unittest.TestCase):
    def test_issue_334_review_comparisons(self):
        if sys.platform != "linux" or sys.version_info[:2] != (3, 11):
            return
        root = Path(__file__).resolve().parents[1]
        module = "tests.invalid_hook_settings_say_what_to_fix.test_skipped_hook_fields.SkippedHookFields."
        fixture = Path("tests/invalid_hook_settings_say_what_to_fix/test_skipped_hook_fields.py")
        observed = "test_each_invalid_field_names_its_hook_and_limits_skip_evidence_to_observed_types"
        controls = "test_repair_clears_only_the_field_gap_and_other_hook_types_ignore_the_field"
        sarif = "test_sarif_gap_distinguishes_a_recorded_prompt_skip_from_an_unverified_agent"
        with tempfile.TemporaryDirectory() as folder:
            checkout = Path(folder) / "reader"
            subprocess.run(["git", "clone", "-q", "--local", str(root), str(checkout)], check=True, timeout=45)

            def select(sha):
                subprocess.run(["git", "checkout", "-q", "--detach", sha], cwd=checkout, check=True, timeout=20)
                shutil.copyfile(root / fixture, checkout / fixture)

            def case(label, method, expected, field=None):
                run = subprocess.run([sys.executable, "-B", "-m", "unittest", "-q", module + method],
                                     cwd=checkout, text=True, capture_output=True, timeout=90)
                summary = [line for line in run.stderr.splitlines() if line.startswith(("OK", "FAILED", "Ran "))]
                print("Review #334", label, "exit", run.returncode, "; ".join(summary), flush=True)
                self.assertEqual(run.returncode, expected, run.stderr[-3500:])
                if expected:
                    self.assertIn("FAIL:", run.stderr)
                    self.assertNotIn("ERROR:", run.stderr)
                if field:
                    self.assertIn(f"field='{field}'", run.stderr)

            select("106a29c750fffa17a483268c7b55655f085113ec")
            case("base invalid matrix", observed, 1)
            case("base valid controls", controls, 0)
            case("base SARIF probe", sarif, 1)
            (checkout / fixture).unlink()
            select("701de90f3f1effd16712ff45fe9bec8f48a19d25")
            case("implementation invalid matrix", observed, 0)
            case("implementation valid controls", controls, 0)
            case("implementation SARIF probe", sarif, 1)
            source = checkout / "stay_safe" / "claude.py"
            original = source.read_text(encoding="utf-8")
            for field in ("once", "statusMessage", "shell", "headers", "allowedEnvVars", "input", "model"):
                for word, method, condition in (("too permissive", observed, f'field != "{field}" and '),
                                                ("too strict", controls, f'field == "{field}" or ')):
                    target = "not option.accepts(handler[field])"
                    self.assertEqual(original.count(target), 1)
                    source.write_text(original.replace(target, f"({condition}{target})"), encoding="utf-8")
                    case(field + " " + word, method, 1, field)
            source.write_text(original, encoding="utf-8")
