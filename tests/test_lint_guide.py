"""Behavioral checks for the guide-me lint script."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/guide-me/scripts"
sys.path.insert(0, str(SCRIPTS))
from lint_guide import lint, main

CLEAN = """# Guide: Release

Started: 2026-01-01

## Next steps, in order

1. REL1: rotate the deploy key

## Open user items

- REL2 — approve the rollout window

## Track REL — Release

- [ ] REL1 — (agent) rotate the deploy key ([task](task.md))
- [ ] REL2 — (user) approve the rollout window
- [x] REL0 — [details](task.md)
"""


class LintGuideTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.write("task.md", "# Task\n")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def codes(self, text, **options):
        report = lint(self.write("GUIDE_ME.md", text), **options)
        return [code for _, code, _ in report["findings"]]

    def git(self, *args):
        identity = ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid"]
        subprocess.run(["git", "-C", str(self.root), *identity, *args], check=True, capture_output=True)

    def test_clean_guide(self):
        self.assertEqual(self.codes(CLEAN), [])
        self.assertEqual(main([str(self.root / "GUIDE_ME.md")]), 0)

    def test_git_state(self):
        for status in ("v2 is pushed on next", "PR 65 merged into next", "not merged until decided"):
            self.assertEqual(self.codes(CLEAN + f"\nNote: {status}.\n"), ["git-state"], status)
        allowed = "Push and merge after review; leave uncommitted files (`646f446`, `merged.md`)."
        self.assertEqual(self.codes(CLEAN + f"\n{allowed}\n"), [])

    def test_step_ids(self):
        sub_step = CLEAN + "- [ ] REL2.1 — (agent) check the new key\n- [ ] REL3–REL4 — (agent) publish the release notes\n"
        self.assertEqual(self.codes(sub_step), [])
        self.assertEqual(self.codes(CLEAN + "- [ ] Step 5 — publish the release notes\n"), ["step-id"])
        self.assertEqual(self.codes(CLEAN + "- [ ] OPS3 — publish the release notes\n"), ["step-id"])
        self.assertEqual(self.codes(CLEAN + "- [ ] REL1 — publish the release notes\n"), ["step-id-duplicate"])

    def test_track_headings(self):
        step = "\n- [ ] DOC1 — publish the release notes\n"
        self.assertEqual(self.codes(CLEAN + "\n## Track DOC and F — Docs\n" + step), ["track-heading"])
        self.assertEqual(self.codes(CLEAN + "\n## Track REL — Docs\n" + step), ["track-heading"])
        self.assertEqual(self.codes(CLEAN + "\n## Track D — Docs\n" + step), ["track-heading"])
        bare = CLEAN + "- [ ] REL5 — see [details](task.md)\n"
        self.assertEqual(self.codes(bare), ["step-action"])

    def test_missing_guide(self):
        self.assertEqual(main([str(self.root / "absent.md")]), 2)

    def test_next_step_that_only_points_elsewhere(self):
        for entry in ("REL1 — [owning details](task.md)", "[REL1](task.md)", "REL1", "Step 4: see the issue #12"):
            with self.subTest(entry=entry):
                text = CLEAN.replace("1. REL1: rotate the deploy key", f"1. {entry}")
                self.assertEqual(self.codes(text), ["step-action"])

    def test_open_step_without_action_and_empty_user_items(self):
        text = CLEAN.replace("- REL2 — approve the rollout window", "- None")
        text = text.replace("(user) approve the rollout window", "(user) [owning details](task.md)")
        self.assertEqual(self.codes(text), ["step-action"])

    def test_blank_lines_do_not_count_but_headings_need_them(self):
        filler = "## Notes\n\n" + "".join(f"line {number}\n\n" for number in range(100 - 11))
        self.assertEqual(self.codes(CLEAN + "\n" + filler), [])
        self.assertEqual(self.codes(CLEAN + "\n" + filler + "one more\n"), ["file-lines"])
        squeezed = CLEAN.replace("## Open user items\n\n", "## Open user items\n")
        self.assertEqual(self.codes(squeezed), ["heading-spacing"])

    def test_byte_step_and_track_limits(self):
        long_step = "- [ ] REL3 — (agent) rotate the " + "x" * 200 + "\n"
        self.assertEqual(self.codes(CLEAN + long_step), ["step-length"])
        self.assertEqual(self.codes(CLEAN + "\n" + "é" * 7500 + "\n"), ["file-bytes"])
        many = "".join(f"- [ ] REL{n} — (agent) rotate key\n" for n in range(3, 15))
        self.assertEqual(self.codes(CLEAN + many), ["track-lines"])

    def test_wrapped_step(self):
        self.assertEqual(self.codes(CLEAN + "  continued on a second line\n"), ["step-wrapped"])

    def test_fenced_code_is_not_parsed(self):
        self.assertEqual(self.codes(CLEAN + "\n```\n# comment\n- [ ] [x](gone.md)\n```\n"), [])

    def test_missing_link_and_external_links(self):
        extra = "\n[web](https://example.invalid/a) [top](#guide) [there](task.md#task) [gone](gone.md)\n\n[ref]: also-gone.md\n"
        self.assertEqual(self.codes(CLEAN + extra), ["link-missing", "link-missing"])

    def test_tracked_guide_reports_what_its_commit_would_miss(self):
        self.git("init", "-q")
        self.write(".gitignore", "secret.md\n")
        text = CLEAN + "\n[draft](notes/draft.md) [folder](notes) [secret](secret.md)\n"
        self.write("notes/draft.md", "draft\n")
        self.write("secret.md", "x\n")
        self.assertEqual(self.codes(text), [], "an untracked guide has no commit to complete")
        self.git("add", "GUIDE_ME.md", ".gitignore", "task.md")
        self.git("commit", "-qm", "Fixture")
        self.write("task.md", "# Changed\n")
        report = lint(self.root / "GUIDE_ME.md")
        self.assertEqual(
            sorted({code for _, code, _ in report["findings"]}),
            ["link-ignored", "link-uncommitted", "link-untracked"],
        )
        self.assertEqual(sorted(report["commit_with_guide"]), ["notes", "notes/draft.md", "task.md"])

    def test_tracked_option_applies_before_the_first_add(self):
        self.git("init", "-q")
        self.assertIn("link-untracked", self.codes(CLEAN, tracked=True))


if __name__ == "__main__":
    unittest.main()
