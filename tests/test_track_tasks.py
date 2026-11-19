"""Behavioral checks for portable task storage, migration and synchronization."""

import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/track-tasks/scripts"
sys.path.insert(0, str(SCRIPTS))
import yaml
from workflow_core import WorkflowError, defaults, render_registry, render_task
from validate_workflow import inspect, require_valid
from migrate_workflow import apply_changes, plan_migration
from sync_skills import synchronize


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cfg = defaults("development")
        self.write_config()

    def write(self, name, text):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def write_config(self, filename="track-tasks.yaml"):
        self.write(filename, yaml.safe_dump(self.cfg, allow_unicode=True, sort_keys=False))

    def add_task(self, identifier="feature-01", state="open", metadata=None, body=None):
        name = identifier.rsplit("-", 1)[0]
        data = {"id": identifier, "dependencies": [], "related": [], "recurrence": None}
        data.update(metadata or {})
        self.write(f"{self.cfg['root']}/{name}/{self.cfg['overview']}", f"# Target\n\nSpec ID: {name}\n\nScope.\n")
        p = f"{self.cfg['root']}/{name}/{self.cfg['tasks']}/{self.cfg['buckets'][state]}/{identifier}-work.md"
        return self.write(p, render_task(data, body or "\n# Complete the task\n\nOutcome.\n\n## Acceptance\n\nThe artifact is verified.\n"))

    def test_exclude_skips_listed_directories_only(self):
        self.add_task("feature-01", "closed")
        self.cfg["closure"] = "compact"
        self.cfg["buckets"]["closed"] = "done"
        self.write_config()
        self.write("build/page.md", "[x](../.scratch/feature/issues/done/feature-01-work.md)\n")
        self.assertTrue(any("build/page.md" in e for e in inspect(self.root, "track-tasks.yaml")["errors"]))
        self.cfg["exclude"] = ["build"]
        self.write_config()
        self.assertFalse(any("build/page.md" in e for e in inspect(self.root, "track-tasks.yaml")["errors"]))

    def git_commit(self):
        for args in (["init", "-q"], ["add", "."], ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Fixture"]):
            subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def plain(self, state="backlog", identifier="feature-01", blocked=""):
        self.write(".scratch/feature/spec.md", "# Feature\n\nSpec ID: feature\n\nScope.\n")
        return self.write(f".scratch/feature/issues/{state}/{identifier}-work.md", f"# Complete work\n\nIssue ID: {identifier}\n" + (f"Blocked by: {blocked}\n" if blocked else "") + "\nDesired result and acceptance.\n")

    def test_empty_project_and_empty_registry(self):
        require_valid(self.root, "track-tasks.yaml")
        self.write(".scratch/closed-issues.md", render_registry({}, self.cfg["registry_columns"]))
        require_valid(self.root, "track-tasks.yaml")

    def test_both_layouts_and_custom_paths(self):
        for layout in ("human", "development"):
            self.cfg = defaults(layout)
            self.cfg["root"] = "custom"
            self.cfg["tasks"] = "work"
            self.cfg["buckets"] = {"open": "waiting", "active": "started", "closed": "finished"}
            self.write_config()
            path = self.add_task()
            require_valid(self.root, "track-tasks.yaml")
            path.unlink()
            path.parent.parent.parent.joinpath(self.cfg["overview"]).unlink()

    def test_archive_without_git_preserves_outcome(self):
        self.cfg = defaults("human")
        self.write_config()
        self.add_task(state="closed", metadata={"closure": {"resolution": "completed", "outcome": "Offer accepted", "references": ["offer.pdf"]}})
        report = require_valid(self.root, "track-tasks.yaml")
        self.assertEqual(report["closed"]["feature-01"]["outcome"], "Offer accepted")

    def test_archive_requires_resolution(self):
        self.cfg = defaults("human")
        self.write_config()
        self.add_task(state="closed")
        self.assertTrue(inspect(self.root, "track-tasks.yaml")["errors"])

    def test_compact_completed_and_discarded(self):
        self.add_task(metadata={"dependencies": ["old-01"]})
        records = {"old-01": {"resolution": "completed", "outcome": "Ready", "reference": "—"}}
        registry = self.write(".scratch/closed-issues.md", render_registry(records, self.cfg["registry_columns"]))
        require_valid(self.root, "track-tasks.yaml")
        registry.write_text(registry.read_text().replace("completed", "discarded"))
        self.assertIn("discarded", "\n".join(inspect(self.root, "track-tasks.yaml")["errors"]))

    def test_aliases_and_directional_related(self):
        self.add_task(metadata={"related": ["other-01"]})
        other = self.add_task("other-01")
        self.write(".scratch/feature/spec.md", "# Feature\n\nSpec ID: feature\nAliases: other\n")
        target = self.root / ".scratch/feature/issues/backlog/other-01-work.md"
        other.rename(target)
        (self.root / ".scratch/other/spec.md").unlink()
        require_valid(self.root, "track-tasks.yaml")

    def test_unicode_size_limit(self):
        self.add_task()
        self.write(".scratch/feature/spec.md", "# Feature\n\nSpec ID: feature\n" + "ä" * 4000)
        self.assertIn("4000", "\n".join(inspect(self.root, "track-tasks.yaml")["errors"]))

    def test_relationship_errors_and_cycles(self):
        self.add_task(metadata={"dependencies": ["feature-02"], "related": ["missing-01"]})
        self.add_task("feature-02", metadata={"dependencies": ["feature-01"]})
        errors = "\n".join(inspect(self.root, "track-tasks.yaml")["errors"])
        self.assertIn("cycle", errors)
        self.assertIn("unknown", errors)

    def test_duplicate_ids(self):
        first = self.add_task()
        self.write(str(first.relative_to(self.root)).replace("-work.md", "-duplicate.md"), first.read_text())
        self.assertIn("duplicate", "\n".join(inspect(self.root, "track-tasks.yaml")["errors"]))

    def test_duplicate_yaml_and_unknown_fields(self):
        path = self.add_task()
        path.write_text(path.read_text().replace("id: feature-01", "id: feature-01\nid: feature-02"))
        self.assertIn("duplicate YAML", "\n".join(inspect(self.root, "track-tasks.yaml")["errors"]))
        self.add_task(metadata={"unexpected": True})
        self.assertIn("unknown frontmatter", "\n".join(inspect(self.root, "track-tasks.yaml")["errors"]))

    def test_recurrence_dates_and_optional_fields(self):
        self.add_task(metadata={"owner": "Anna", "due": "2028-02-29", "recurrence": {"interval": "P3M", "due": "2027-01"}})
        require_valid(self.root, "track-tasks.yaml")
        self.add_task(metadata={"recurrence": {"interval": "P0M", "due": "2027-02-29"}})
        self.assertGreaterEqual(len(inspect(self.root, "track-tasks.yaml")["errors"]), 2)

    def test_unquoted_recurrence_date_rejected(self):
        path = self.add_task(metadata={"recurrence": {"interval": "P3M", "due": "2027-01"}})
        path.write_text(path.read_text().replace('"2027-01"', "2027-01"))
        self.assertIn("quoted", "\n".join(inspect(self.root, "track-tasks.yaml")["errors"]))

    def test_unsafe_configuration_paths(self):
        self.cfg["root"] = "../outside"
        self.write_config()
        with self.assertRaises(WorkflowError):
            inspect(self.root, "track-tasks.yaml")

    def test_symlink_configuration_root_rejected(self):
        (self.root / ".scratch").symlink_to(self.root / "elsewhere")
        with self.assertRaises(WorkflowError):
            inspect(self.root, "track-tasks.yaml")

    def test_preview_does_not_write_and_migration_is_idempotent(self):
        path = self.plain()
        original = path.read_bytes()
        report, changes, baseline = plan_migration(self.root, "track-tasks.yaml")
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(report["before"]["feature-01"]["state"], "open")
        apply_changes(self.root, changes, baseline)
        require_valid(self.root, "track-tasks.yaml")
        again, changes, _ = plan_migration(self.root, "track-tasks.yaml")
        self.assertEqual(changes, {})

    def test_closed_migration_requires_review_and_exact_git_history(self):
        path = self.plain("done")
        report, _, _ = plan_migration(self.root, "track-tasks.yaml")
        self.assertEqual(len(report["unresolved"]), 1)
        review = {"feature-01": {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "resolution": "completed", "outcome": "Work verified", "reference": "—", "knowledge_reviewed": True}}
        with self.assertRaisesRegex(WorkflowError, "Git HEAD"):
            plan_migration(self.root, "track-tasks.yaml", review)
        self.git_commit()
        self.write("README.md", "# Repo\n\n[feature-01](.scratch/feature/issues/done/feature-01-work.md)\n")
        report, changes, baseline = plan_migration(self.root, "track-tasks.yaml", review)
        apply_changes(self.root, changes, baseline)
        self.assertFalse(path.exists())
        self.assertIn("closed-issues.md", (self.root / "README.md").read_text())
        self.assertEqual(report["after"]["feature-01"]["outcome"], "Work verified")

    def test_source_edit_after_preview_is_protected(self):
        path = self.plain()
        _, changes, baseline = plan_migration(self.root, "track-tasks.yaml")
        path.write_text(path.read_text() + "Concurrent edit.\n")
        with self.assertRaisesRegex(WorkflowError, "source changed"):
            apply_changes(self.root, changes, baseline)

    def test_candidate_failure_leaves_original_intact(self):
        path = self.plain(blocked="missing-01")
        before = path.read_bytes()
        with self.assertRaisesRegex(WorkflowError, "unknown issue"):
            plan_migration(self.root, "track-tasks.yaml")
        self.assertEqual(path.read_bytes(), before)

    def test_layout_migration_preserves_relationships_and_links(self):
        self.add_task(metadata={"dependencies": ["feature-02"]})
        self.add_task("feature-02")
        self.write("README.md", "# Repo\n\n[task](.scratch/feature/issues/backlog/feature-01-work.md)\n")
        self.cfg["root"] = "projects"
        self.cfg["tasks"] = "tasks"
        self.cfg["buckets"] = {"open": "open", "active": "active", "closed": "closed"}
        self.write_config("target.yaml")
        report, changes, baseline = plan_migration(self.root, "target.yaml", from_config="track-tasks.yaml")
        apply_changes(self.root, changes, baseline)
        self.assertEqual(report["after"]["feature-01"]["dependencies"], ["feature-02"])
        self.assertIn("projects/feature/tasks/open", (self.root / "README.md").read_text())
        self.assertFalse((self.root / "track-tasks.yaml").exists())
        require_valid(self.root, "target.yaml")

    def test_setup_only_creates_configuration(self):
        result = subprocess.run([sys.executable, str(SCRIPTS / "track_tasks.py"), "setup", "--root", str(self.root), "--config", "human.yaml", "--apply"], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / "projekte").exists())

    def test_empty_compact_overview_requires_committed_content(self):
        self.write(".scratch/feature/spec.md", "# Feature\n\nSpec ID: feature\n")
        with self.assertRaisesRegex(WorkflowError, "Git HEAD"):
            plan_migration(self.root, "track-tasks.yaml")


    def test_concurrent_edit_to_unmodified_record_is_protected(self):
        self.plain()
        other = self.add_task("feature-02")
        _, changes, baseline = plan_migration(self.root, "track-tasks.yaml")
        other.write_text(other.read_text() + "Concurrent note.\n")
        with self.assertRaisesRegex(WorkflowError, "source changed"):
            apply_changes(self.root, changes, baseline)

    def test_concurrent_addition_changes_inventory(self):
        self.plain()
        _, changes, baseline = plan_migration(self.root, "track-tasks.yaml")
        self.write("additional.md", "# Concurrent record\n")
        with self.assertRaisesRegex(WorkflowError, "inventory changed"):
            apply_changes(self.root, changes, baseline)

    def test_layout_move_protects_existing_decision_collection(self):
        self.cfg["decisions"]["path"] = "{project}/decisions"
        self.write_config()
        self.add_task()
        self.write(".scratch/feature/decisions/0001-choice.md", "# Choice\n\nStatus: accepted\n")
        self.cfg["root"] = "projects"
        self.write_config("target.yaml")
        with self.assertRaisesRegex(WorkflowError, "decision records"):
            plan_migration(self.root, "target.yaml", from_config="track-tasks.yaml")

    def test_failed_apply_restores_original_task_bytes(self):
        from unittest.mock import patch
        first = self.plain()
        second = self.plain(identifier="feature-02")
        before = {p: p.read_bytes() for p in (first, second)}
        _, changes, baseline = plan_migration(self.root, "track-tasks.yaml")
        write_bytes = Path.write_bytes
        calls = []
        def fail_second(path, data):
            calls.append(path)
            if len(calls) == 2:
                raise OSError("simulated write failure")
            return write_bytes(path, data)
        with patch.object(Path, "write_bytes", fail_second):
            with self.assertRaisesRegex(OSError, "simulated"):
                apply_changes(self.root, changes, baseline)
        self.assertEqual({p: p.read_bytes() for p in before}, before)


    def test_formatted_registry_and_flat_active_links_are_idempotent(self):
        self.add_task()
        text = "# Closed tasks\n\n| Issue ID | Resolution | Outcome | Durable reference |\n| --- | --- | --- | --- |\n| old-01   | completed  | Ready   | —                 |\n"
        registry = self.write(".scratch/closed-issues.md", text)
        self.write("README.md", "# Repo\n\n[feature-01](.scratch/feature/issues/feature-01-work.md)\n")
        _, changes, baseline = plan_migration(self.root, "track-tasks.yaml")
        self.assertNotIn(".scratch/closed-issues.md", changes)
        apply_changes(self.root, changes, baseline)
        self.assertEqual(registry.read_text(), text)
        self.assertIn("issues/backlog/", (self.root / "README.md").read_text())
        _, changes, _ = plan_migration(self.root, "track-tasks.yaml")
        self.assertFalse(changes)


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source, self.target = self.root / "source", self.root / "target"
        self.source.mkdir()
        self.target.mkdir()
        for skill in ("track-tasks", "record-decision"):
            path = self.source / "skills" / skill
            path.mkdir(parents=True)
            (path / "SKILL.md").write_text("# Fixture\n")
        manifest = self.source / ".claude-plugin/plugin.json"
        manifest.parent.mkdir()
        manifest.write_text('{"version":"1.7.0"}')
        for args in (["init", "-q"], ["add", "."], ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "Fixture"]):
            subprocess.run(["git", "-C", str(self.source), *args], check=True, capture_output=True)

    def test_pinned_sync_preview_repeat_and_offline_check(self):
        report = synchronize(self.target, self.source, "HEAD")
        self.assertTrue(report["write"])
        self.assertFalse((self.target / ".agents").exists())
        synchronize(self.target, self.source, "HEAD", apply=True)
        self.assertEqual(synchronize(self.target, self.source, "HEAD")["write"], [])
        self.assertEqual(synchronize(self.target, check=True)["verified"], 2)

    def test_local_edit_blocks_update(self):
        synchronize(self.target, self.source, "HEAD", apply=True)
        (self.target / ".agents/skills/track-tasks/SKILL.md").write_text("Local edit")
        with self.assertRaisesRegex(ValueError, "changed"):
            synchronize(self.target, self.source, "HEAD", apply=True)

    def test_unmanaged_collision(self):
        path = self.target / ".agents/skills/track-tasks"
        path.mkdir(parents=True)
        (path / "SKILL.md").write_text("Local")
        with self.assertRaisesRegex(ValueError, "collision"):
            synchronize(self.target, self.source, "HEAD", apply=True)

    def test_working_tree_snapshot_identifies_uncommitted_content(self):
        (self.source / "skills/track-tasks/SKILL.md").write_text("# Pending review\n")
        report = synchronize(self.target, self.source, "working-tree", apply=True)
        self.assertTrue(report["revision"].startswith("snapshot:"))
        synchronize(self.target, check=True)

    def test_discovery_symlink_tampering(self):
        synchronize(self.target, self.source, "HEAD", apply=True)
        link = self.target / ".claude/skills/track-tasks"
        link.unlink()
        link.symlink_to("/tmp")
        with self.assertRaisesRegex(ValueError, "symlink"):
            synchronize(self.target, check=True)

    def test_unmanaged_extra_file_is_preserved(self):
        synchronize(self.target, self.source, "HEAD", apply=True)
        path = self.target / ".agents/skills/track-tasks/personal.md"
        path.write_text("Keep")
        with self.assertRaisesRegex(ValueError, "unmanaged"):
            synchronize(self.target, self.source, "HEAD", apply=True)
        self.assertEqual(path.read_text(), "Keep")


    def legacy_target(self):
        synchronize(self.target, self.source, "HEAD", apply=True)
        lockpath = self.target / ".agents/tz-skills.lock.json"
        lock = json.loads(lockpath.read_text())
        for new, old in (("track-tasks", "project-work"), ("record-decision", "decision-records")):
            (self.target / ".agents/skills" / new).rename(self.target / ".agents/skills" / old)
            link = self.target / ".claude/skills" / new
            link.unlink()
            (self.target / ".claude/skills" / old).symlink_to(f"../../.agents/skills/{old}")
            lock["files"] = {k.replace(f"skills/{new}/", f"skills/{old}/"): v for k, v in lock["files"].items()}
        hashes = {k.replace(".agents/", "", 1): v for k, v in lock["files"].items()}
        lock["content_sha256"] = hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        lockpath.write_text(json.dumps(lock))
        (self.target / ".agents/skills/project-work/__pycache__").mkdir()

    def test_legacy_names_upgrade_in_one_sync(self):
        self.legacy_target()
        report = synchronize(self.target, self.source, "HEAD")
        self.assertEqual(report["rename"], {"project-work": "track-tasks", "decision-records": "record-decision"})
        self.assertTrue((self.target / ".agents/skills/project-work/SKILL.md").exists())
        synchronize(self.target, self.source, "HEAD", apply=True)
        self.assertFalse((self.target / ".agents/skills/project-work").exists())
        self.assertFalse((self.target / ".claude/skills/project-work").is_symlink())
        self.assertTrue((self.target / ".agents/skills/track-tasks/SKILL.md").exists())
        self.assertEqual(synchronize(self.target, check=True)["verified"], 2)

    def test_legacy_local_edit_blocks_upgrade(self):
        self.legacy_target()
        (self.target / ".agents/skills/project-work/SKILL.md").write_text("Local edit")
        with self.assertRaisesRegex(ValueError, "changed"):
            synchronize(self.target, self.source, "HEAD", apply=True)

if __name__ == "__main__":
    unittest.main()
