"""Preview-first migrations with reviewed closures and candidate validation."""

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from workflow_core import WorkflowError, config, digest, field, load_yaml, prefix, registry_rows, render_registry, render_task, safe_path, task
from validate_workflow import markdown_files, require_valid


def git_contains(root, path, data):
    result = subprocess.run(["git", "-C", str(root), "show", "HEAD:" + path], capture_output=True)
    if result.returncode or result.stdout != data:
        raise WorkflowError(f"exact current content must exist in Git HEAD before compact deletion: {path}")


def rewrite_links(text, old_path, new_path, moves, root):
    def replace(match):
        raw = match.group(1)
        angled = raw.startswith("<") and raw.endswith(">")
        target = raw[1:-1] if angled else raw
        parts = urlsplit(target)
        if parts.scheme or parts.netloc or not parts.path or target.startswith("/"):
            return match.group(0)
        resolved = (root / old_path).parent.joinpath(unquote(parts.path)).resolve()
        if not resolved.is_relative_to(root):
            return match.group(0)
        relative = resolved.relative_to(root).as_posix()
        destination = moves.get(relative, relative)
        if destination == relative and new_path == old_path:
            return match.group(0)
        updated = Path(os.path.relpath(root / destination, (root / new_path).parent)).as_posix()
        updated = quote(updated, safe="/.-_~")
        updated += ("?" + parts.query if parts.query else "") + ("#" + parts.fragment if parts.fragment else "")
        return "](" + ("<" + updated + ">" if angled else updated) + ")"
    return re.sub(r"\]\((<[^>]+>|[^\s)]+)\)", replace, text)


def plan_migration(root, filename, decisions=None, from_config=None):
    root = Path(root).resolve()
    target = config(root, filename)
    source = config(root, from_config) if from_config else target
    exclude = {*target["exclude"], *source["exclude"]}
    original = {str(p.relative_to(root)): p.read_bytes() for p in markdown_files(root, exclude)}
    for name in {filename, from_config} - {None}:
        original[name] = safe_path(root, name).read_bytes()
    result = dict(original)
    moves, unresolved, before = {}, [], {}
    base = safe_path(root, source["root"])
    registry_path = str(Path(target["root"]) / target["registry"])
    rows = registry_rows(original[registry_path].decode(), target["registry_columns"]) if registry_path in original else {}
    if from_config:
        old_report = require_valid(root, from_config)
        if old_report["closed"] and source["closure"] != target["closure"]:
            raise WorkflowError("closure-policy conversion with closed records requires an explicit reviewed adapter")
        old_registry = str(Path(source["root"]) / source["registry"])
        if old_registry in original and source["closure"] == "compact":
            rows = registry_rows(original[old_registry].decode(), source["registry_columns"])
            if old_registry != registry_path:
                moves[old_registry] = registry_path
                result.pop(old_registry, None)
        if filename != from_config:
            result.pop(from_config, None)
    # Registry rows are part of the before/after inventory as well as task files.
    for identifier, record in rows.items():
        before[identifier] = {"state": "closed", **record}

    for project in sorted(p for p in base.iterdir() if p.is_dir()) if base.exists() else []:
        taskdir = project / source["tasks"]
        paths = sorted(taskdir.rglob("*.md")) if taskdir.exists() else []
        for path in paths:
            old_path = str(path.relative_to(root))
            raw = original.get(old_path)
            if raw is None:
                raise WorkflowError(f"unmanaged/symlink task path: {old_path}")
            text = raw.decode()
            parts = path.relative_to(taskdir).parts
            if len(parts) != 2:
                raise WorkflowError(f"unrecognized task path: {old_path}")
            if from_config:
                state = next((k for k, v in source["buckets"].items() if v == parts[0]), None)
            else:
                state = {"backlog": "open", "doing": "active", "done": "closed"}.get(parts[0])
                state = next((k for k, v in source["buckets"].items() if v == parts[0]), state)
            if state is None:
                raise WorkflowError(f"unknown source bucket: {old_path}")
            plain = not text.startswith("---\n") and not text.startswith("---\r\n")
            if plain:
                identifier = field(text, "Issue ID")
                if not prefix(identifier):
                    raise WorkflowError(f"unrecognized plain task: {old_path}")
                dependencies = [x.strip() for x in (field(text, "Blocked by") or "").split(",") if x.strip()]
                data = {"id": identifier, "dependencies": dependencies, "related": [], "recurrence": None}
                body = "\n" + re.sub(r"^(?:Issue ID|Blocked by):[^\n]*\n", "", text, flags=re.M).lstrip()
            else:
                data, body, _ = task(text)
                for key in ("id", "dependencies", "related"):
                    if key not in data:
                        raise WorkflowError(f"{old_path}: missing frontmatter key {key}")
                identifier = data["id"]
                dependencies = data["dependencies"]
                if not prefix(identifier) or not isinstance(dependencies, list) or not isinstance(data["related"], list):
                    raise WorkflowError(f"{old_path}: invalid id, dependencies or related")
            if identifier in before:
                raise WorkflowError(f"duplicate input ID: {identifier}")
            before[identifier] = {"state": state, "dependencies": dependencies, "related": data.get("related", [])}
            new_path = str(Path(target["root"]) / project.name / target["tasks"] / target["buckets"][state] / path.name)
            if plain and state == "closed":
                review = (decisions or {}).get(identifier)
                if not isinstance(review, dict) or review.get("sha256") != digest(raw) or review.get("knowledge_reviewed") is not True:
                    unresolved.append({"id": identifier, "path": old_path, "sha256": digest(raw), "reason": "review exact source, durable knowledge and closure outcome"})
                    continue
                if review.get("resolution") not in ("completed", "discarded") or any(not isinstance(review.get(k), str) or not review[k].strip() for k in ("outcome", "reference")):
                    raise WorkflowError(f"invalid reviewed closure: {identifier}")
                if target["closure"] == "compact":
                    git_contains(root, old_path, raw)
                    rows[identifier] = {k: review[k] for k in ("resolution", "outcome", "reference")}
                    before[identifier].update(rows[identifier])
                    result.pop(old_path)
                    moves[old_path] = registry_path
                    # Resolve links written with the flat issue path as well.
                    moves[str(path.parent.parent.relative_to(root) / path.name)] = registry_path
                    continue
                data["closure"] = {"resolution": review["resolution"], "outcome": review["outcome"], "references": [review["reference"]]}
            if old_path != new_path and new_path in original:
                raise WorkflowError(f"destination collision: {new_path}")
            result.pop(old_path, None)
            result[new_path] = render_task(data, body).encode() if plain else raw
            if old_path != new_path:
                moves[old_path] = new_path
            flat_alias = str(path.parent.parent.relative_to(root) / path.name)
            if flat_alias not in original:
                moves[flat_alias] = new_path

        if from_config:
            old_decisions = source["decisions"]["path"].replace("{project}", str(project.relative_to(root)))
            new_decisions = target["decisions"]["path"].replace("{project}", str(Path(target["root"]) / project.name))
            old_directory = safe_path(root, old_decisions)
            if old_decisions != new_decisions and old_directory.exists() and any(old_directory.rglob("*.md")):
                raise WorkflowError("existing decision records need an explicit reviewed path migration")

        old_overview = str(project.relative_to(root) / source["overview"])
        new_overview = str(Path(target["root"]) / project.name / target["overview"])
        future_prefix = str(Path(target["root"]) / project.name / target["tasks"]) + "/"
        has_tasks = any(p.startswith(future_prefix) for p in result)
        if old_overview in original:
            if not has_tasks and target["remove_empty_overviews"] and not unresolved:
                git_contains(root, old_overview, original[old_overview])
                result.pop(old_overview, None)
                moves[old_overview] = registry_path
            elif old_overview != new_overview:
                if new_overview in original:
                    raise WorkflowError(f"overview destination collision: {new_overview}")
                result[new_overview] = result.pop(old_overview)
                moves[old_overview] = new_overview

    if unresolved:
        return {"unresolved": unresolved, "changes": [], "before": before, "after": None}, {}, original
    if target["closure"] == "compact" and (rows or registry_path in original):
        existing_rows = registry_rows(original[registry_path].decode(), target["registry_columns"]) if registry_path in original else None
        if existing_rows != rows:
            result[registry_path] = render_registry(rows, target["registry_columns"]).encode()
    reverse_moves = {new: old for old, new in moves.items() if new != registry_path and old in original}
    for name, raw in list(result.items()):
        if not name.endswith(".md"):
            continue
        old_name = reverse_moves.get(name, name)
        result[name] = rewrite_links(raw.decode(), old_name, name, moves, root).encode()
    changes = {name: result.get(name) for name in set(original) | set(result) if original.get(name) != result.get(name)}
    with tempfile.TemporaryDirectory(prefix="track-tasks-candidate-") as temp:
        candidate = Path(temp)
        for name, raw in result.items():
            dest = safe_path(candidate, name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
        report = require_valid(candidate, filename)
    after = {identifier: {"state": "closed", **record} for identifier, record in report["closed"].items()}
    after.update(report["active"])
    if set(before) != set(after):
        raise WorkflowError("before/after task inventory differs")
    for identifier, old in before.items():
        new = after[identifier]
        if old["state"] != new["state"]:
            raise WorkflowError(f"state changed for {identifier}")
        if old["state"] != "closed" and any(old[k] != new[k] for k in ("dependencies", "related")):
            raise WorkflowError(f"relationships changed for {identifier}")
        if "outcome" in old and any(old[k] != new[k] for k in ("resolution", "outcome", "reference")):
            raise WorkflowError(f"closure outcome changed for {identifier}")
    summary = {"unresolved": [], "changes": [{"path": p, "action": "delete" if raw is None else "write"} for p, raw in sorted(changes.items())], "before": before, "after": after}
    return summary, changes, original


def apply_changes(root, changes, original, exclude=()):
    root = Path(root).resolve()
    current_markdown = {str(p.relative_to(root)) for p in markdown_files(root, exclude)}
    expected_markdown = {name for name in original if name.endswith(".md")}
    if current_markdown != expected_markdown:
        raise WorkflowError("source inventory changed since preview")
    for name in original.keys() | changes.keys():
        path = safe_path(root, name)
        current = path.read_bytes() if path.exists() else None
        if current != original.get(name):
            raise WorkflowError(f"source changed since preview: {name}")
    written = []
    try:
        for name, raw in sorted(changes.items()):
            path = safe_path(root, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            written.append(name)
            if raw is None:
                path.unlink()
            else:
                path.write_bytes(raw)
    except BaseException:
        for name in reversed(written):
            path = root / name
            if name in original:
                path.write_bytes(original[name])
            else:
                path.unlink(missing_ok=True)
        raise
