# Migration

Read current and target configurations and inspect affected records. Preserve
unrelated work. A preview computes edits, ambiguous cases and before/after ID
inventories in memory; it writes no files.

## Existing local issue tracker

```sh
python3 SKILL_DIR/scripts/project_work.py migrate --root PROJECT --config CONFIG
python3 SKILL_DIR/scripts/project_work.py migrate --root PROJECT --config CONFIG --decisions REVIEW.json --apply
```

The plain adapter recognizes `Issue ID:` and optional `Blocked by:` in task bodies
under `backlog`, `doing`, and `done`. Active tasks receive the common frontmatter;
their bodies remain recognizable. Already converted records are preserved.
Review outcomes and ensure active tasks state observable acceptance before applying.

Each plain `done` record needs an explicit reviewed entry in a JSON mapping by ID:
`sha256` of original bytes, `resolution` (`completed` or `discarded`), `outcome`,
`reference` (durable link or `—`), and `knowledge_reviewed: true`. The tool reports
missing reviews instead of inferring results from words such as "done". Read each
record and transfer lasting information first. Compact deletion additionally checks
that the original bytes exist in Git HEAD. Migration makes no commits.

References are rewritten only for Markdown links resolving to moved/removed files
inside the project. Code blocks, quoted paths and prose references require the
agent's targeted search and review. Compact closure links target the completion
registry; preserve stable IDs in the surrounding text. Empty overview deletion also
requires exact Git history; update its incoming links to the registry.

## Layout changes

Add `--from-config CURRENT_CONFIG` with a distinct target `--config` to migrate an
already configured tracker. The tool maps source overview/task/bucket paths to the
target layout, preserves IDs and metadata, and updates relative Markdown links.
Closure-policy conversion with existing closed records requires a separate reviewed
migration; the tool stops rather than manufacturing archived bodies or erasing them.
Changing language does not translate existing task prose. Moving an existing decision
collection requires an explicit reviewed mapping; the task adapter stops before
changing paths that would orphan those records.

## Free-form work

For guides, notes or task lists, identify ownership before creating files. Create
an explicit source-to-task mapping, transfer only the selected task's requirements
and acceptance, and replace its detailed source entry with a link. Keep sequence in
the guide. Protect domain records, observations, user actions and specialized
decisions. Do not parse arbitrary checkboxes as software issues.

## Verification and recovery

The tool validates a temporary candidate before touching the source. It checks the
inventory of IDs, state, relationships and outcomes, preflights source inventory and file hashes,
and rolls back writes if applying fails. An unchanged rerun has no file edits.
Review the emitted comparison and run `check` independently. Tools never commit,
push, call external services or operate devices. Keep Git history for compact
records; use archive closure for projects without that history.
