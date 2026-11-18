"""Read-only validation of configured project/task structures."""

import re
from pathlib import Path

import yaml
from workflow_core import WorkflowError, config, field, prefix, registry_rows, safe_path, task, valid_due

IGNORED = {".git", "node_modules", ".venv", ".tools", ".agents", ".claude", "build", "build-check", "build-prod", "build-local", ".next", ".next-runs", ".tmp", "daten", "output", "inventory"}


def markdown_files(root):
    for item in root.iterdir():
        if item.is_symlink():
            continue
        if item.is_dir() and item.name not in IGNORED:
            yield from markdown_files(item)
        elif item.is_file() and item.suffix == ".md":
            yield item


def inspect(root, filename):
    root = Path(root).resolve()
    cfg = config(root, filename)
    base = safe_path(root, cfg["root"])
    errors, active, closed, owners, overview_files = [], {}, {}, {}, {}

    def error(path, message):
        errors.append(f"{Path(path).relative_to(root)}: {message}")

    reg = safe_path(root, str(Path(cfg["root"]) / cfg["registry"]))
    if reg.exists() and cfg["closure"] == "compact":
        try:
            closed = registry_rows(reg.read_text(), cfg["registry_columns"])
        except WorkflowError as exc:
            error(reg, str(exc))

    projects = sorted(p for p in base.iterdir() if p.is_dir()) if base.exists() else []
    records, spec_count = [], 0
    for project in projects:
        safe_path(root, str(project.relative_to(root)))
        overview = project / cfg["overview"]
        taskdir = project / cfg["tasks"]
        safe_path(root, str(overview.relative_to(root)))
        safe_path(root, str(taskdir.relative_to(root)))
        paths = sorted(taskdir.rglob("*.md")) if taskdir.exists() else []
        if not paths and not (overview.exists() and cfg["remove_empty_overviews"]):
            continue
        spec_count += 1
        if not overview.exists():
            error(overview, "missing project overview")
            text = ""
        else:
            text = overview.read_text()
            if not text.startswith("# "):
                error(overview, "overview must start with H1")
        if cfg["overview_limit"] and len(text) > cfg["overview_limit"]:
            error(overview, f"{len(text)} characters exceeds the {cfg['overview_limit']}-character spec limit")
        key = field(text, cfg["overview_id"]) or project.name
        if not prefix(key + "-01") or key != project.name:
            error(overview, "spec path must use Spec ID")
        aliases = [x.strip() for x in (field(text, "Aliases") or "").split(",") if x.strip()]
        for name in [key, *aliases]:
            if not prefix(name + "-01") or name in owners:
                error(overview, f"duplicate or invalid project key {name}")
            owners[name] = project.name
        overview_files[project.name] = overview
        if not paths and cfg["remove_empty_overviews"]:
            error(overview, "spec has no active issues and must be removed")
        for path in paths:
            safe_path(root, str(path.relative_to(root)))
            parts = path.relative_to(taskdir).parts
            if len(parts) != 2 or parts[0] not in cfg["buckets"].values():
                error(path, "invalid task bucket/path")
                continue
            state = next(k for k, v in cfg["buckets"].items() if v == parts[0])
            if state == "closed" and cfg["closure"] == "compact":
                error(path, f"bucket {parts[0]} is invalid; use closure registry")
            text = path.read_text()
            try:
                data, body, raw = task(text)
            except WorkflowError as exc:
                error(path, str(exc))
                continue
            required = {"id", "dependencies", "related", "recurrence"}
            allowed = required | {"owner", "due", "closure"}
            for name in required - data.keys():
                error(path, f"missing frontmatter key {name}")
            for name in data.keys() - allowed:
                error(path, f"unknown frontmatter key {name}")
            identifier = data.get("id")
            if not prefix(identifier):
                error(path, "invalid Issue ID")
                continue
            if not path.name.startswith(identifier + "-"):
                error(path, "filename must begin with Issue ID")
            if identifier in active or identifier in closed:
                error(path, f"duplicate Issue ID {identifier}")
            if not re.match(r"^\r?\n# [^\r\n]+\r?\n", body):
                error(path, "expected a nonempty H1 immediately after frontmatter")
            if "owner" in data and (not isinstance(data["owner"], str) or not data["owner"].strip()):
                error(path, "owner must be a nonempty string")
            if "due" in data and not valid_due(data["due"]):
                error(path, "due must be quoted YYYY-MM or YYYY-MM-DD")
            relations = {}
            for name in ("dependencies", "related"):
                values = data.get(name)
                relations[name] = []
                if not isinstance(values, list):
                    error(path, f"{name} must be an array")
                    continue
                for value in values:
                    if not prefix(value):
                        error(path, f"{name} contains an invalid Issue ID")
                    elif value in relations[name]:
                        error(path, f"{name} contains duplicate Issue ID {value}")
                    else:
                        relations[name].append(value)
            recurrence = data.get("recurrence")
            if recurrence is not None:
                if not isinstance(recurrence, dict) or set(recurrence) != {"interval", "due"}:
                    error(path, "recurrence must contain interval and due")
                else:
                    if not isinstance(recurrence["interval"], str) or not re.fullmatch(r"P[1-9]\d*M", recurrence["interval"]):
                        error(path, "recurrence interval must be an ISO 8601 calendar-month interval")
                    if not valid_due(recurrence["due"]):
                        error(path, "recurrence due must be YYYY-MM or YYYY-MM-DD")
                    node = yaml.compose(raw)
                    rec_node = next((v for k, v in node.value if k.value == "recurrence"), None)
                    due_node = next((v for k, v in rec_node.value if k.value == "due"), None) if isinstance(rec_node, yaml.MappingNode) else None
                    if due_node is None or due_node.style not in ("'", '"'):
                        error(path, "recurrence due must be quoted")
            if state == "closed":
                closure = data.get("closure")
                if not isinstance(closure, dict) or set(closure) != {"resolution", "outcome", "references"}:
                    error(path, "archive closure requires resolution, outcome and references")
                    closure = {}
                if closure.get("resolution") not in ("completed", "discarded") or not isinstance(closure.get("outcome"), str) or not closure.get("outcome", "").strip():
                    error(path, "invalid archive resolution/outcome")
                if not isinstance(closure.get("references"), list) or any(not isinstance(x, str) or not x for x in closure.get("references", [])):
                    error(path, "archive references must be a list of strings")
                closed[identifier] = {"resolution": closure.get("resolution"), "outcome": closure.get("outcome"), "reference": closure.get("references")}
            else:
                if "closure" in data:
                    error(path, "active task cannot have closure metadata")
                active[identifier] = {"state": state, **relations}
            records.append((path, identifier, state, project.name, relations))

    for path, identifier, state, project, relations in records:
        if owners.get(prefix(identifier)) != project:
            error(path, f"issue {identifier} has no matching owning spec/alias")
        for name, values in relations.items():
            for target in values:
                if target == identifier:
                    error(path, f"{name} references the issue itself")
                elif target not in active and target not in closed:
                    error(path, f"{name} references unknown issue {target}")
                elif state != "closed" and name == "dependencies" and closed.get(target, {}).get("resolution") == "discarded":
                    error(path, f"dependencies references discarded issue {target}")
        for target in set(relations["dependencies"]) & set(relations["related"]):
            error(path, f"{target} appears in both dependencies and related")

    visiting, visited = set(), set()

    def visit(identifier):
        if identifier in visiting:
            errors.append(f"dependency cycle at {identifier}")
            return
        if identifier in visited:
            return
        visiting.add(identifier)
        for target in active[identifier]["dependencies"]:
            if target in active:
                visit(target)
        visiting.remove(identifier)
        visited.add(identifier)

    for identifier in active:
        visit(identifier)
    if cfg["closure"] == "compact":
        marker = "/" + cfg["tasks"] + "/" + cfg["buckets"]["closed"] + "/"
        for path in markdown_files(root):
            if re.search(r"\]\([^)]*" + re.escape(marker), path.read_text()):
                error(path, f"links to removed {cfg['tasks']}/{cfg['buckets']['closed']}/ path")
    return {"errors": errors, "projects": spec_count, "active": active, "closed": closed}


def require_valid(root, filename):
    report = inspect(root, filename)
    if report["errors"]:
        raise WorkflowError("\n".join(report["errors"]))
    return report
