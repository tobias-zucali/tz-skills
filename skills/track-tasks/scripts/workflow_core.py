"""Configuration and task records shared by offline track-tasks tools."""

import copy
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

try:
    import yaml
except ImportError as exc:
    raise SystemExit("Install scripts/requirements.txt in a separate tools environment.") from exc


class WorkflowError(ValueError):
    pass


class UniqueLoader(yaml.SafeLoader):
    pass


def unique_mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise WorkflowError(f"duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


def load_yaml(text):
    try:
        return yaml.load(text, Loader=UniqueLoader)
    except (yaml.YAMLError, TypeError) as exc:
        raise WorkflowError(f"invalid YAML: {exc}") from exc


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_path(root, relative):
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise WorkflowError(f"invalid relative path: {relative!r}")
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts or relative == ".":
        raise WorkflowError(f"path must stay inside project: {relative}")
    root = Path(root).resolve()
    candidate = root / path
    if not candidate.resolve().is_relative_to(root):
        raise WorkflowError(f"path escapes project: {relative}")
    for part in [candidate, *candidate.parents]:
        if part == root:
            break
        if part.is_symlink():
            raise WorkflowError(f"managed path is a symlink: {relative}")
    return candidate


def defaults(layout):
    human = layout == "human"
    return {
        "schema": 1, "language": "de" if human else "en",
        "profile": "general" if human else "development",
        "root": "projekte" if human else ".scratch",
        "overview": "übersicht.md" if human else "spec.md",
        "tasks": "aufgaben" if human else "issues",
        "buckets": {"open": "offen" if human else "backlog",
                    "active": "in-arbeit" if human else "doing",
                    "closed": "abgeschlossen" if human else "done"},
        "closure": "archive" if human else "compact",
        "registry": "abschlüsse.md" if human else "closed-issues.md",
        "registry_columns": ["Aufgabe", "Ergebnisart", "Ergebnis", "Dauerhafte Referenz"] if human
        else ["Issue ID", "Resolution", "Outcome", "Durable reference"],
        "overview_id": "Spec ID", "overview_limit": None if human else 4000,
        "remove_empty_overviews": not human,
        "fallback_project": "allgemeines" if human else "findings",
        "decisions": {"profile": "general" if human else "adr",
                      "path": "{project}/entscheidungen" if human else "docs/adr"},
    }


def config(root, filename):
    value = load_yaml(safe_path(root, filename).read_text())
    expected = set(defaults("human"))
    if not isinstance(value, dict) or not expected <= set(value) <= expected | {"exclude"}:
        raise WorkflowError(f"configuration must contain exactly: {', '.join(sorted(expected))} (optional: exclude)")
    exclude = value.setdefault("exclude", [])
    if not isinstance(exclude, list) or any(not isinstance(x, str) or not re.fullmatch(r"[^/\\.][^/\\]*|\.[^/\\.][^/\\]*", x) for x in exclude):
        raise WorkflowError("exclude must list single directory names")
    if value["schema"] != 1 or value["profile"] not in ("general", "development"):
        raise WorkflowError("unsupported schema or profile")
    if value["closure"] not in ("archive", "compact"):
        raise WorkflowError("closure must be archive or compact")
    if not isinstance(value["language"], str) or not value["language"]:
        raise WorkflowError("language must be nonempty")
    for key in ("root", "registry"):
        safe_path(root, value[key])
    for key in ("overview", "tasks", "fallback_project"):
        if not isinstance(value[key], str) or not re.fullmatch(r"[^/\\.][^/\\]*", value[key]):
            raise WorkflowError(f"{key} must be a single path segment")
    buckets = value["buckets"]
    if not isinstance(buckets, dict) or set(buckets) != {"open", "active", "closed"}:
        raise WorkflowError("buckets must map open, active and closed")
    if any(not isinstance(x, str) or not re.fullmatch(r"[^/\\.][^/\\]*", x) for x in buckets.values()):
        raise WorkflowError("bucket names must be single path segments")
    if len(set(buckets.values())) != 3:
        raise WorkflowError("bucket names must be distinct")
    if value["overview"] == value["tasks"]:
        raise WorkflowError("overview and tasks paths collide")
    if not isinstance(value["overview_id"], str) or not value["overview_id"]:
        raise WorkflowError("overview_id must be nonempty")
    if value["overview_limit"] is not None and (type(value["overview_limit"]) is not int or value["overview_limit"] < 1):
        raise WorkflowError("overview_limit must be a positive integer or null")
    if type(value["remove_empty_overviews"]) is not bool:
        raise WorkflowError("remove_empty_overviews must be boolean")
    columns = value["registry_columns"]
    if not isinstance(columns, list) or len(columns) != 4 or any(not isinstance(x, str) or not x or "|" in x for x in columns) or len(set(columns)) != 4:
        raise WorkflowError("registry_columns must be four distinct nonempty labels")
    decisions = value["decisions"]
    if not isinstance(decisions, dict) or set(decisions) != {"profile", "path"} or decisions["profile"] not in ("general", "adr"):
        raise WorkflowError("invalid decisions profile/path")
    if not isinstance(decisions["path"], str) or "{" in decisions["path"].replace("{project}", "") or "}" in decisions["path"].replace("{project}", ""):
        raise WorkflowError("unsupported decision path placeholder")
    safe_path(root, decisions["path"].replace("{project}", value["root"] + "/example"))
    return value


def field(text, name):
    match = re.search(r"^" + re.escape(name) + r":\s*(.+)$", text, re.M)
    return match.group(1).strip() if match else None


def prefix(identifier):
    return identifier.rsplit("-", 1)[0] if isinstance(identifier, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]*-\d+", identifier) else None


def valid_due(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?", value):
        return False
    try:
        dt.date.fromisoformat(value if len(value) == 10 else value + "-01")
        return True
    except ValueError:
        return False


def task(text):
    match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n(.*)\Z", text, re.S)
    if not match:
        raise WorkflowError("missing YAML frontmatter")
    metadata = load_yaml(match.group(1))
    if not isinstance(metadata, dict):
        raise WorkflowError("frontmatter must be a mapping")
    return metadata, match.group(2), match.group(1)


def render_task(metadata, body):
    class TaskDumper(yaml.SafeDumper):
        pass

    def represent_string(dumper, value):
        return dumper.represent_scalar("tag:yaml.org,2002:str", value, style='"' if valid_due(value) else None)

    TaskDumper.add_representer(str, represent_string)
    return "---\n" + yaml.dump(metadata, Dumper=TaskDumper, allow_unicode=True, sort_keys=False).rstrip() + "\n---\n" + body


def registry_rows(text, columns):
    rows = [line.strip() for line in text.splitlines() if line.strip().startswith("|")]
    cells = lambda row: [x.strip() for x in row.strip("|").split("|")]
    if len(rows) < 2 or cells(rows[0]) != columns:
        raise WorkflowError("expected columns " + " | ".join(columns))
    result = {}
    for row in rows[2:]:
        values = cells(row)
        if len(values) != 4:
            raise WorkflowError("closure table needs four columns")
        identifier, resolution, outcome, reference = values
        if not prefix(identifier) or resolution not in ("completed", "discarded") or not outcome or not reference:
            raise WorkflowError(f"invalid closure record: {identifier}")
        if identifier in result:
            raise WorkflowError(f"duplicate Issue ID {identifier}")
        result[identifier] = {"resolution": resolution, "outcome": outcome, "reference": reference}
    return result


def render_registry(rows, columns):
    lines = ["# " + ("Abschlüsse" if columns[0] == "Aufgabe" else "Closed tasks"), "", "| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
    for identifier, record in rows.items():
        values = [identifier, record["resolution"], record["outcome"], record["reference"]]
        if any("|" in x or "\n" in x for x in values):
            raise WorkflowError("closure cells must be single-line and contain no pipes")
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines) + "\n"
