# Setup and configuration

Offer two starting layouts, then adapt names and paths to the user's project.

```text
projekte/                          .scratch/
  heating/                           feature/
    übersicht.md                       spec.md
    aufgaben/                          issues/
      offen/                             backlog/
      in-arbeit/                         doing/
      abgeschlossen/                   closed-issues.md
    entscheidungen/                  docs/adr/
```

The left layout uses the general profile and archive closure. The right uses the
development profile and compact closure with Git detail history. Either layout can
use either profile and closure policy. Keep existing directory names when useful.

Use one workflow YAML, named by the project's agent instructions. The CLI requires
its project-relative path explicitly; `--root` defaults to the current directory.
Generate a preview with `track_tasks.py setup --layout human|development`.
`--apply` writes the configuration only; it creates no empty project directories.
Existing differing configuration is a migration, not a setup overwrite.

Example human configuration (the generator supplies every field):

```yaml
schema: 1
language: de
profile: general
root: projekte
overview: übersicht.md
tasks: aufgaben
buckets:
  open: offen
  active: in-arbeit
  closed: abgeschlossen
closure: archive
registry: abschlüsse.md
registry_columns: [Aufgabe, Ergebnisart, Ergebnis, Dauerhafte Referenz]
overview_id: 'Spec ID'
overview_limit: null
remove_empty_overviews: false
fallback_project: allgemeines
decisions:
  profile: general
  path: '{project}/entscheidungen'
```

Optional `exclude: [name, ...]` lists extra directory names (generated output,
build copies) whose Markdown the link check, link rewriting and migration inventory
skip, at any depth. Dependency, VCS and tool folders (`.git`, `node_modules`,
`.venv`, `.tools`, `.agents`, `.claude`, `.next`, `__pycache__`) are always skipped.

`registry` is relative to `root` and used for compact closure. Archive tasks keep
their closure metadata in the task file. Decision paths are project-relative;
`{project}` expands to the owning project directory beneath `root`. Root, overview,
task-directory and bucket names are paths, not assumptions in the validator.
Bucket and overview names are single path segments. Paths stay within the project;
managed paths use real directories rather than symlinks. Language controls prose;
YAML keys and machine-readable status/resolution values stay stable.

An overview owns tasks by its `Spec ID: key` line or, when omitted, by its directory
name. `Aliases: key, key` assigns absorbed prefixes to that overview. Use the owning
prefix for new IDs. A configured size limit measures Unicode characters. Apply
empty-overview removal only to tracker-owned overviews, never to operational READMEs.

Keep local facts in project documentation and reference it from agent instructions:
record exclusions, collection-project assignment, decision vocabulary, acceptance
commands and commit permissions. Configuration owns structure, not duplicated rules.

## Tools and versioned copies

Python 3.9+ and PyYAML are tool requirements. Install the pinned requirements into
a tools virtual environment, separately from application dependencies:

```sh
python3 -m venv .tools/track-tasks
.tools/track-tasks/bin/python -m pip install -r SKILL_DIR/scripts/requirements.txt
```

Ignore `.tools/`. Existing Python with the pinned dependency also works. Tool runs
never install packages or access the network implicitly.

`sync_skills.py --source TZ_CHECKOUT --revision COMMIT --target PROJECT --apply`
vendors both skills under `.agents/skills/`, records source and per-file hashes in
`.agents/tz-skills.lock.json`, and adds project-relative Claude discovery symlinks.
Without `--apply`, it previews. `--check --target PROJECT` verifies offline.
Updates check all managed hashes and discovery symlinks before replacing files.
Unmanaged collisions and local edits stop the update. Project instructions must
name the local skills so plugin installation is optional.

An explicit `--revision working-tree` supports uncommitted review: the lock names
the base commit and a content-addressed snapshot, not a fictitious commit. All
consumers use the same snapshot. After the source commit is approved, sync from that
commit; identical content retains its snapshot hash and gains committed provenance.
