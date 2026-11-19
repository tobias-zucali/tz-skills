#!/usr/bin/env python3
"""Preview and synchronize pinned track-tasks/record-decision copies, offline."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILLS = ("track-tasks", "record-decision")
LOCK = ".agents/tz-skills.lock.json"
# Skills renamed in 2.0.0; a lock written under an old name upgrades in one sync.
LEGACY = {"project-work": "track-tasks", "decision-records": "record-decision"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(source, *args):
    return subprocess.check_output(["git", "-C", str(source), *args])


def managed(target, name):
    root = target.resolve()
    path = root / name
    if Path(name).is_absolute() or ".." in Path(name).parts or not path.resolve().is_relative_to(root):
        raise ValueError(f"unsafe managed path: {name}")
    for parent in [path, *path.parents]:
        if parent == root:
            break
        if parent.is_symlink():
            raise ValueError(f"managed path is symlink: {name}")
    return path


def verify(target, lock):
    if lock.get("schema") != 1 or not isinstance(lock.get("files"), dict):
        raise ValueError("invalid skill lock")
    used = set()
    for name, expected in lock["files"].items():
        skill = next((x for x in (*SKILLS, *LEGACY) if name.startswith(f".agents/skills/{x}/")), None)
        if skill is None:
            raise ValueError(f"unexpected managed file: {name}")
        used.add(skill)
        path = managed(target, name)
        if not path.is_file() or sha(path.read_bytes()) != expected:
            raise ValueError(f"managed file changed or missing: {name}")
    for skill in sorted(used):
        path = managed(target, f".agents/skills/{skill}")
        if path.exists():
            for file in path.rglob("*"):
                if file.is_symlink():
                    raise ValueError(f"unexpected symlink: {file}")
                if file.is_file() and "__pycache__" not in file.parts and str(file.relative_to(target)) not in lock["files"]:
                    raise ValueError(f"unmanaged file in skill: {file.relative_to(target)}")
        link = target / ".claude/skills" / skill
        if not link.is_symlink() or os.readlink(link) != f"../../.agents/skills/{skill}":
            raise ValueError(f"discovery symlink changed or missing: {link}")
    hashes = {name.replace(".agents/", "", 1): value for name, value in lock["files"].items()}
    if sha(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()) != lock.get("content_sha256"):
        raise ValueError("skill content digest does not match lock")


def synchronize(target, source=None, revision=None, apply=False, check=False):
    target = Path(target).resolve()
    lockpath = managed(target, LOCK)
    previous = json.loads(lockpath.read_text()) if lockpath.exists() else None
    if previous:
        verify(target, previous)
    if check:
        if not previous:
            raise ValueError("missing skill lock")
        return {"verified": len(previous["files"]), "revision": previous["source_revision"]}
    if not source or not revision:
        raise ValueError("--source and --revision are required for synchronization")
    source = Path(source).resolve()
    files = {}
    if revision == "working-tree":
        base = git(source, "rev-parse", "HEAD").decode().strip()
        for skill in SKILLS:
            directory = source / "skills" / skill
            for path in sorted(directory.rglob("*")):
                if path.is_symlink():
                    raise ValueError("source skills must contain real files")
                if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                    files[str(path.relative_to(source))] = path.read_bytes()
        version = json.loads((source / ".claude-plugin/plugin.json").read_text())["version"]
    else:
        base = git(source, "rev-parse", "--verify", revision + "^{commit}").decode().strip()
        paths = git(source, "ls-tree", "-r", "--name-only", base, "--", *("skills/" + x for x in SKILLS)).decode().splitlines()
        for name in paths:
            mode = git(source, "ls-tree", base, "--", name).decode().split()[0]
            if mode not in ("100644", "100755"):
                raise ValueError(f"unsupported source mode: {name}")
            files[name] = git(source, "show", base + ":" + name)
        version = json.loads(git(source, "show", base + ":.claude-plugin/plugin.json"))["version"]
    for skill in SKILLS:
        if "skills/" + skill + "/SKILL.md" not in files:
            raise ValueError(f"missing source skill: {skill}")
    hashes = {name: sha(raw) for name, raw in files.items()}
    content_hash = sha(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode())
    lock = {"schema": 1, "source_repository": "https://github.com/tobias-zucali/tz-skills",
            "source_base_commit": base, "source_revision": "snapshot:" + content_hash if revision == "working-tree" else base,
            "version": version, "content_sha256": content_hash,
            "files": {".agents/" + name: value for name, value in hashes.items()}}
    output = {".agents/" + name: raw for name, raw in files.items()}
    output[LOCK] = (json.dumps(lock, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    oldfiles = set(previous["files"]) if previous else set()
    for name in output:
        path = managed(target, name)
        if name not in oldfiles and name != LOCK and path.exists():
            raise ValueError(f"unmanaged destination collision: {name}")
    for skill in SKILLS:
        directory = managed(target, f".agents/skills/{skill}")
        if directory.exists() and not previous:
            raise ValueError(f"unmanaged skill directory: {directory}")
        # Refuse a symlinked discovery parent before creating links beneath it.
        managed(target, ".claude/skills")
        link = target / ".claude/skills" / skill
        if (link.exists() or link.is_symlink()) and (not link.is_symlink() or os.readlink(link) != f"../../.agents/skills/{skill}"):
            raise ValueError(f"discovery collision: {link}")
    remove = oldfiles - set(lock["files"])
    legacy = [x for x in LEGACY if any(name.startswith(f".agents/skills/{x}/") for name in oldfiles)]
    changes = {name: raw for name, raw in output.items() if not (target / name).exists() or (target / name).read_bytes() != raw}
    report = {"revision": lock["source_revision"], "write": sorted(changes), "remove": sorted(remove),
              "rename": {x: LEGACY[x] for x in legacy}}
    if not apply:
        return report
    backup = {name: (target / name).read_bytes() if (target / name).exists() else None for name in changes.keys() | remove}
    made_links, dropped_links, dropped_dirs = [], [], []
    try:
        for name, raw in changes.items():
            path = managed(target, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        for name in remove:
            managed(target, name).unlink()
        for old in legacy:
            link = target / ".claude/skills" / old
            if link.is_symlink():
                dropped_links.append((link, os.readlink(link)))
                link.unlink()
            directory = managed(target, f".agents/skills/{old}")
            for cache in sorted(directory.rglob("__pycache__")):
                shutil.rmtree(cache)
            for sub in sorted((x for x in directory.rglob("*") if x.is_dir()), reverse=True):
                sub.rmdir()
                dropped_dirs.append(sub)
            directory.rmdir()
            dropped_dirs.append(directory)
        for skill in SKILLS:
            link = target / ".claude/skills" / skill
            link.parent.mkdir(parents=True, exist_ok=True)
            if not link.is_symlink():
                link.symlink_to(f"../../.agents/skills/{skill}")
                made_links.append(link)
        verify(target, lock)
    except BaseException:
        for name, raw in backup.items():
            path = target / name
            if raw is None:
                path.unlink(missing_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
        for link in made_links:
            link.unlink()
        for link, destination in dropped_links:
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(destination)
        raise
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True)
    parser.add_argument("--source")
    parser.add_argument("--revision")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    print(json.dumps(synchronize(args.target, args.source, args.revision, args.apply, args.check), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
