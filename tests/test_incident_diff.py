import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("check_incident_diff", ROOT / "scripts" / "check_incident_diff.py")
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)

CATALOG = (ROOT / "incidents.md").read_text(encoding="utf-8")
LAST = max(guard.parse(CATALOG)[2])
ENTRY = (
    "\n## I{n}. Agent deleted a folder\n"
    "- Harness: Example agent 1.0, Linux. Permission mode not stated.\n"
    "- What happened: the user asked for a cleanup. The agent ran `rm -rf build` in the wrong folder.\n"
    "- Enabling condition: Not established.\n"
    "- Source: [Example issue #1](https://example.com/issues/1)\n"
)


def with_entries(*numbers):
    return CATALOG.rstrip("\n") + "\n" + "".join(ENTRY.format(n=n) for n in numbers)


class IncidentDiffTests(unittest.TestCase):
    def test_the_current_catalog_passes_against_itself(self):
        self.assertEqual(guard.problems(["incidents.md"], CATALOG, CATALOG), [])

    def test_a_well_formed_entry_with_the_next_id_passes(self):
        self.assertEqual(guard.problems(["incidents.md"], CATALOG, with_entries(LAST + 1)), [])

    def test_a_further_source_and_one_sentence_on_an_existing_entry_pass(self):
        source = next(line for line in CATALOG.splitlines() if line.startswith("- Source: ["))
        extended = source.replace("- Source: ", "- Sources: ") + " · [Second report](https://example.com/2)"
        happened = next(line for line in CATALOG.splitlines() if line.startswith("- What happened: "))
        after = CATALOG.replace(source, extended, 1).replace(happened, happened + " A second user reported the same.", 1)
        self.assertEqual(guard.problems(["incidents.md"], CATALOG, after), [])

    def test_one_sentence_inserted_inside_an_existing_line_passes(self):
        happened = next(line for line in CATALOG.splitlines() if line.startswith("- What happened: ") and ". " in line)
        cut = happened.index(". ") + 2
        changed = happened[:cut] + "A second user reported the same. " + happened[cut:]
        self.assertEqual(guard.problems(["incidents.md"], CATALOG, CATALOG.replace(happened, changed, 1)), [])

    def test_another_changed_file_is_named(self):
        self.assertEqual(guard.problems(["incidents.md", "stay_safe/rules.py"], CATALOG, CATALOG),
                         ["files other than incidents.md changed: stay_safe/rules.py"])

    def test_a_rewritten_line_is_reported(self):
        happened = next(line for line in CATALOG.splitlines() if line.startswith("- What happened: "))
        after = CATALOG.replace(happened, "- What happened: something else.", 1)
        self.assertTrue(any("rewritten" in problem for problem in guard.problems(["incidents.md"], CATALOG, after)))

    def test_a_removed_source_link_is_reported(self):
        source = next(line for line in CATALOG.splitlines() if line.startswith("- Source: ["))
        after = CATALOG.replace(source, "- Source: [Other](https://example.com/other)", 1)
        self.assertTrue(any("source links removed" in problem for problem in guard.problems(["incidents.md"], CATALOG, after)))

    def test_a_skipped_or_reused_id_is_reported(self):
        self.assertTrue(any("expected" in problem
                            for problem in guard.problems(["incidents.md"], CATALOG, with_entries(LAST + 2))))
        self.assertTrue(any("more than one entry" in problem
                            for problem in guard.problems(["incidents.md"], CATALOG, with_entries(LAST))))

    def test_more_than_three_new_entries_are_reported(self):
        after = with_entries(*range(LAST + 1, LAST + 5))
        self.assertIn("4 new entries, limit 3", guard.problems(["incidents.md"], CATALOG, after))

    def test_a_long_field_and_a_curly_quote_in_a_new_entry_are_reported(self):
        long_entry = with_entries(LAST + 1).replace(
            "- Enabling condition: Not established.", "- Enabling condition: " + "word " * 36 + "it’s.")
        found = guard.problems(["incidents.md"], CATALOG, long_entry)
        self.assertTrue(any("Enabling condition has 37 words, limit 35" in problem for problem in found))
        self.assertTrue(any("curly quote" in problem for problem in found))


if __name__ == "__main__":
    unittest.main()
