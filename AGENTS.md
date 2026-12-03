# Agent instructions for tz-skills

**Naming:** `tz` is the owner's initials (Tobias Zucali), not "timezone".
`tz-skills` means "Tobias Zucali's skills". Nothing in this repo is about
time zones, so never describe it that way or expand the name to "timezone".

This repo is a collection of skills (`skills/<name>/SKILL.md`),
packaged as a Claude Code plugin. The `.claude-plugin/` directory is the only
part of this repo allowed to assume Claude Code specifically — the skill
content itself (each `SKILL.md`) is meant to be usable by any AI agent that
reads this format, independent of that packaging.

- To add or change a skill, follow "Adding a new skill" in `README.md`.
- Before writing or editing any `SKILL.md`, read `docs/SKILL_DESIGN.md` —
  frontmatter conventions, the Definition of done section, and the
  cross-agent portability rule.
- The track-tasks tools use Python 3.9+ and the pinned dependency in
  `skills/track-tasks/scripts/requirements.txt`. Run their behavioral tests with
  `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v` in that
  tools environment. The guide-me lint script uses only the Python standard
  library; the same test command covers it. Other skills use Markdown instructions.
- Structurally validate every changed skill with
  `uv run --with pyyaml python ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py <skill-directory>`.
  Run this command normally first. If it fails because the sandbox cannot
  initialize or write to uv's user cache, immediately rerun the same command
  with the required filesystem permission. Do not switch to a fresh temporary
  cache unless network access is available, because uv would need to download
  PyYAML again.
  Behaviorally validate changes in proportion to their scope:
  - For a narrow behavioral fix, replay the reported failure scenario in an
    isolated temporary directory and verify the expected decision or outcome.
  - For a new skill, a substantial workflow change, or a change without a clear
    regression scenario, run `skills/skill-debug` against a realistic task.
  Keep generated validation artifacts outside the repository unless they are
  intentionally part of the change.
- Keep `SKILL.md` bodies agent-neutral: don't name a specific tool by its
  exact Claude Code name as the only way to do something. Describe the
  action generically, and note the matching tool as the preferred path when
  the running agent has one.
