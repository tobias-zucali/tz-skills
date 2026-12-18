#!/usr/bin/env python3
"""Check the mechanical rules of a GUIDE_ME.md file. Read-only; standard library only.

Exit status: 0 no findings, 1 findings, 2 the guide could not be checked.
"""

import argparse
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

MAX_LINES = 100  # non-blank
MAX_BYTES = 15000
MAX_STEP_CHARS = 200
MAX_TRACK_LINES = 15  # non-blank, heading included

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*)$")
CHECKBOX = re.compile(r"^\[([ xX])\]\s*(.*)$")
INLINE_LINK = re.compile(r"!?\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\s*(<[^>]*>|(?:[^()\s]|\([^()\s]*\))*)(?:\s+\"[^\"]*\")?\s*\)")
REFERENCE_DEF = re.compile(r"^\s{0,3}\[[^\]^]+\]:\s*(<[^>]*>|\S+)")
CODE_SPAN = re.compile(r"`[^`]*`")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]+:")
TRACK_TITLE = re.compile(r"^Track ([A-Z]{2,8})(?:\s*[—–:-]\s*\S.*)?$")

# Status that Git answers itself. Past participles only, so that actions such as
# "push and merge" pass, as do "uncommitted" warnings and commit-hash pointers.
GIT_STATE = re.compile(r"\b(?:pushed|unpushed|merged|unmerged)\b", re.IGNORECASE)

# Text that does not say what to do: markers, step IDs and pointer phrases.
MARKERS = re.compile(r"\((?:agent|user)\)|\[priority\]", re.IGNORECASE)
IDENTIFIER = re.compile(r"\b[A-Z]{2,8}\d+(?:\.\d+)?\b|(?:\b[^\W\d_]+[-_ ]?)?#?\b\d+[a-z]?\b|#\d+|\b[A-Z]\b")
FILLER = set(
    "a an the see also in of for to from at on and or per as is "
    "owning owner detail details record records link links linked issue ticket task "
    "step track item entry doc docs file here there above below".split()
)


def parse(text):
    """Return one (number, line, in_code) tuple per physical line."""
    result, fence = [], None
    for number, line in enumerate(text.splitlines(), 1):
        match = FENCE.match(line)
        if fence:
            result.append((number, line, True))
            if match and match.group(1).startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
        elif match:
            fence = match.group(1)
            result.append((number, line, True))
        else:
            result.append((number, line, False))
    return result


def names_action(body):
    visible = INLINE_LINK.sub(lambda m: m.group(1), body)
    visible = IDENTIFIER.sub(" ", MARKERS.sub(" ", visible))
    words = [w for w in re.findall(r"[^\W\d_]{2,}", visible) if w.lower() not in FILLER]
    return len(words) >= 2


def check_size(text, lines, findings):
    count = sum(1 for _, line, _ in lines if line.strip())
    size = len(text.encode("utf-8"))
    if count > MAX_LINES:
        findings.append((0, "file-lines", f"{count} non-blank lines, limit {MAX_LINES}"))
    if size > MAX_BYTES:
        findings.append((0, "file-bytes", f"{size} bytes, limit {MAX_BYTES}"))
    return count, size


def check_git_state(lines, findings):
    for number, line, in_code in lines:
        if in_code:
            continue
        match = GIT_STATE.search(INLINE_LINK.sub(lambda m: m.group(1), CODE_SPAN.sub("code", line)))
        if match:
            findings.append((number, "git-state", f"'{match.group(0)}' records status that Git answers; read it from Git"))


def check_headings_and_tracks(lines, findings):
    track = None  # [number, title, non-blank count]

    def close():
        if track and track[2] > MAX_TRACK_LINES:
            findings.append((track[0], "track-lines", f"'{track[1]}' has {track[2]} non-blank lines, limit {MAX_TRACK_LINES}"))

    for index, (number, line, in_code) in enumerate(lines):
        heading = None if in_code else HEADING.match(line)
        if heading:
            close()
            title = heading.group(2).strip()
            track = [number, title, 0] if title.startswith("Track ") else None
            before = index > 0 and lines[index - 1][1].strip()
            after = index + 1 < len(lines) and lines[index + 1][1].strip()
            if before or after:
                findings.append((number, "heading-spacing", "heading needs a blank line before and after"))
        if track and line.strip():
            track[2] += 1
    close()


def check_steps(lines, findings):
    section, step_indent = "", None
    for number, line, in_code in lines:
        if in_code:
            step_indent = None
            continue
        heading = HEADING.match(line)
        if heading:
            section, step_indent = heading.group(2).strip().lower(), None
            continue
        item = ITEM.match(line)
        if step_indent is not None and line.strip() and len(line) - len(line.lstrip()) > step_indent:
            findings.append((number, "step-wrapped", "a step must stay on one physical line"))
            continue
        step_indent = None
        if not item:
            continue
        box = CHECKBOX.match(item.group(2))
        ordering = section.startswith(("next steps", "open user items"))
        if not (box or ordering):
            continue
        step_indent = len(item.group(1))
        if len(line) > MAX_STEP_CHARS:
            findings.append((number, "step-length", f"{len(line)} characters, limit {MAX_STEP_CHARS}"))
        done = box and box.group(1).lower() == "x"
        body = box.group(2) if box else item.group(2)
        if not done and body.strip().lower() not in ("none", "none.") and not names_action(body):
            findings.append((number, "step-action", "does not name its action without following a link"))


def check_step_ids(lines, findings):
    """In tracks, every step starts with a unique ID carrying its track's prefix."""
    prefix, prefixes, seen = None, set(), set()
    for number, line, in_code in lines:
        if in_code:
            continue
        heading = HEADING.match(line)
        if heading:
            title = heading.group(2).strip()
            prefix = None
            if title.startswith("Track "):
                match = TRACK_TITLE.match(title)
                if not match or match.group(1) in prefixes:
                    findings.append((number, "track-heading", "a track heading is 'Track <PREFIX> — <name>' with its own prefix of 2-8 capital letters"))
                else:
                    prefix = match.group(1)
                    prefixes.add(prefix)
            continue
        item = ITEM.match(line)
        box = CHECKBOX.match(item.group(2)) if item else None
        if not (prefix and box):
            continue
        step = rf"{prefix}\d+(?:\.\d+)?"
        match = re.match(rf"({step})(?:–{step})?(?=\s|:|$)", box.group(2))
        if not match:
            findings.append((number, "step-id", f"a step in track {prefix} starts with an ID such as {prefix}1 or {prefix}1.2"))
        elif match.group(1) in seen:
            findings.append((number, "step-id-duplicate", f"{match.group(1)} is used twice"))
        else:
            seen.add(match.group(1))


def link_targets(lines):
    for number, line, in_code in lines:
        if in_code:
            continue
        definition = REFERENCE_DEF.match(line)
        if definition:
            yield number, definition.group(1)
            continue
        for match in INLINE_LINK.finditer(CODE_SPAN.sub("code", line)):
            yield number, match.group(2)


def git(directory, *args):
    try:
        return subprocess.run(["git", "-C", str(directory), *args], capture_output=True, text=True)
    except FileNotFoundError:
        return None


def repository(guide):
    result = git(guide.parent, "rev-parse", "--show-toplevel")
    return Path(result.stdout.strip()).resolve() if result and result.returncode == 0 else None


def check_links(guide, lines, tracked, findings):
    """Report broken targets; for a tracked guide, targets its commit would not carry."""
    root = repository(guide)
    if root and not tracked:
        result = git(root, "ls-files", "--error-unmatch", "--", str(guide))
        tracked = result is not None and result.returncode == 0
    pending = []
    for number, raw in link_targets(lines):
        target = raw.strip("<>")
        if not target or target.startswith(("#", "//")) or SCHEME.match(target):
            continue
        name = unquote(target.split("#", 1)[0].split("?", 1)[0])
        path = (guide.parent / name).resolve()
        if not path.exists():
            findings.append((number, "link-missing", f"{name} does not exist"))
            continue
        if not (root and tracked) or path == guide:
            continue
        if path != root and root not in path.parents:
            findings.append((number, "link-outside-repo", f"{name} is outside the guide's repository"))
            continue
        relative = path.relative_to(root).as_posix()
        if git(root, "check-ignore", "-q", "--", relative).returncode == 0:
            findings.append((number, "link-ignored", f"{relative} is ignored by Git"))
            continue
        status = git(root, "--literal-pathspecs", "status", "--porcelain", "--untracked-files=all", "--", relative)
        if status.returncode != 0:
            findings.append((number, "link-unchecked", f"Git status failed for {relative}"))
        elif status.stdout:
            untracked = any(entry.startswith("??") for entry in status.stdout.splitlines())
            code = "link-untracked" if untracked else "link-uncommitted"
            findings.append((number, code, f"{relative} belongs in the guide's commit"))
            if relative not in pending:
                pending.append(relative)
    return pending


def lint(guide, tracked=False):
    guide = Path(guide).resolve()
    text = guide.read_bytes().decode("utf-8")
    lines = parse(text)
    findings = []
    count, size = check_size(text, lines, findings)
    check_git_state(lines, findings)
    check_headings_and_tracks(lines, findings)
    check_steps(lines, findings)
    check_step_ids(lines, findings)
    pending = check_links(guide, lines, tracked, findings)
    return {"findings": sorted(findings), "lines": count, "bytes": size, "commit_with_guide": pending}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("guide", nargs="?", default="GUIDE_ME.md")
    parser.add_argument("--tracked", action="store_true", help="check link targets as if the guide were already tracked")
    args = parser.parse_args(argv)
    try:
        report = lint(args.guide, args.tracked)
    except (OSError, UnicodeDecodeError) as error:
        print(f"cannot check {args.guide}: {error}", file=sys.stderr)
        return 2
    for number, code, message in report["findings"]:
        location = f"{args.guide}:{number}" if number else args.guide
        print(f"{location}: {code}: {message}")
    if report["commit_with_guide"]:
        print("commit with the guide: " + ", ".join(report["commit_with_guide"]))
    print(
        f"{len(report['findings'])} finding(s); "
        f"{report['lines']}/{MAX_LINES} non-blank lines, {report['bytes']}/{MAX_BYTES} bytes"
    )
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
