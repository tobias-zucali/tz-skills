---
name: track-tasks
description: Set up, maintain, migrate, or check local projects and tasks with stable IDs, dependencies, recurring work, and configurable folders. Use when the user wants to add, update, close, set up, migrate or check tasks, issues or project work in local files, including nontechnical work; keep domain records in their owning systems.
---

# Track tasks

Read the project's agent instructions and its named workflow YAML first. Read only
the affected task, its overview, dependencies and related sources. Use the project
copy of this skill when its instructions name one. `SKILL_DIR` below means the
directory containing this SKILL.md. The project controls language,
authorization, specialized records and acceptance; this skill owns task mechanics.

## Set up

Inspect existing folders, guides and record owners before proposing changes. Show
both adjustable layouts in [setup](references/setup.md), map existing content to
them, and show the concrete configuration and file movements before applying.
Reuse choices the user has already made. Ask only for unresolved choices.
Create an overview or task folder when actual work needs it. Preserve domain-owned
records: accounting corrections, bookings and model inputs remain in their systems.

## Maintain

Read [the workflow contract](references/workflow.md) when creating, changing or
closing a task. Keep each fact in one place: guides hold sequence and links;
tasks hold detailed outcomes and acceptance; durable facts live in documentation.
The development profile adds commit preparation and implementation evidence. Use
the general profile for nontechnical work, including work without Git.

For consequential choices, use the configured record-decision skill if available,
or read the project's decision rules. A task's closure requires verified acceptance;
software tests, physical actions and financial writes follow project authorization.

## Migrate

Read [migration](references/migration.md). Run the preview, inspect ambiguous cases,
and resolve them from evidence before applying. Use the bundled tools for recognized
formats; prepare an explicit mapping for prose tasks. Moving configuration paths or
status folders is a migration too. Preserve stable IDs, ownership and references.

## Check

Run `python3 SKILL_DIR/scripts/track_tasks.py check --root PROJECT --config CONFIG`.
Install `scripts/requirements.txt` into a separate tools environment when needed;
checks are offline after setup. Use that environment's Python for all tool commands.
Run `sync_skills.py --check --target PROJECT` to check vendored skill integrity.
Report failures precisely; a clean structural check does not establish acceptance.

## Definition of done

- [ ] The requested setup, task operation, migration or check has a concrete result.
- [ ] Configuration and project rules determine paths, profile and record ownership.
- [ ] Changed tasks retain IDs, dependencies and checkable acceptance criteria.
- [ ] Migration previews and before/after inventories account for every affected ID.
- [ ] Structural checks pass, or the exact unresolved condition is reported.
- [ ] Guides and durable sources link to the owning records; protected data is intact.
