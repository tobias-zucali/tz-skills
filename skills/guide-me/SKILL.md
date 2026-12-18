---
name: guide-me
description: Step-by-step guided walkthrough of a task list, setup process, or multi-part goal. Breaks work into reportable steps, tracks done/open state in GUIDE_ME.md, and pauses for confirmation after each step unless the user has set auto mode; also keeps long-running multi-track programmes resumable. Use when the user wants to be walked/guided through something, asks to go step by step, or invokes /guide-me.
---

Guide the user through a task (a TODO list, a setup process, a migration, anything
multi-part) one step at a time, at a pace they control. You are the guide, not an
autopilot: never rush ahead of what the user has confirmed.

## 0. Detect an existing guide

Before anything else, check for `GUIDE_ME.md` in the current working directory.

- **If it exists**: read it and run the [resume check](#resume-check) before any
  state summary or question. Correct verified factual drift and compact in the same
  turn; report the lint result and what changed, then summarize done / in progress /
  open. Ask whether to resume this guide, append new tasks to it, or
  start a fresh one (which replaces it — confirm before overwriting). Honour its mode
  line (see [Pace modes](#pace-modes)) and its format (step list or programme, see
  section 4). A guide whose mode line names a coordinator also follows the
  `coordinate` skill.
- **If the user's prompt includes new tasks while a `GUIDE_ME.md` already exists**:
  default to appending the new tasks to the open list rather than replacing it,
  unless they say otherwise.
- **If none exists**: proceed to step 1.

### Resume check

Use today's date in the user's timezone. Check [who else is writing](#one-writer)
first; a session that is not the writer reports what it finds and changes nothing.
Before asking the user anything:

1. Reconcile every dated or derivable fact in `Current state` (or equivalent state
   entries in a step-list guide) with its live source: Git, the owning tracker,
   deployment checks. Re-read linked records for open steps. Inspect commands before
   running them; derive state with read-only checks, not deployments or other changes.
   A date or a command in the guide is evidence to check, not proof it is still true.
   The one permitted exception is refreshing remote Git refs (a fetch) when access
   permits; otherwise identify remote Git claims as locally cached, not verified
   remote state.
2. Run the [lint script](#lint-script), then lint the whole guide for these defects,
   which include what the script cannot judge:
   - past due dates or gates on open work (not historical start, completion, or
     verification dates); flag them as overdue, never silently move the deadline;
   - work completed in its owning tracker or Git but still open here; verify the
     whole step's outcome, including any user acceptance, before marking it done.
     With Git or tracker evidence but no recorded acceptance, keep the step open and
     make its next action "awaiting acceptance of <commit or record>";
   - missing file, issue, ADR, or link targets; distinguish a missing target from
     one that cannot be checked with available access;
   - open steps, next steps, or open user items that do not name their action without
     following a link (an ID alone, or a link reading "owning details");
   - in a guide tracked by Git, link targets that are untracked, ignored, or have
     uncommitted changes;
   - duplicate state descriptions or competing priority, sequence, or resume blocks;
   - file, step, or track sizes over the limits below, and volatile facts without
     a derivation command or an explicit `verified YYYY-MM-DD` marker.
3. Correct factual drift in place and apply the compaction rules in section 4;
   keep a before/after mapping of open items so none disappear. Factual corrections
   and duplicate removal do not require plan approval; changes to scope still follow
   section 3. If a source is inaccessible, replace the current-truth assertion with
   `unverified` and the check still needed; retain any last verified date as history.
   When two entries conflict and neither source can settle it (owner, priority, date),
   keep the value from the step's track entry, adopt the later-dated order, and list
   the conflict under `Open user items`.
   Do not invent a result, declare blocked work done, or ask the user to supply facts
   you can check yourself.
4. Report a short lint result before the state summary: overdue items, corrected
   stale claims, broken references, duplicate sections merged, compaction counts,
   files that belong in the guide's commit, entries waiting to move to their owner,
   and unresolved checks (or explicitly say no defects found). Ask only about
   remaining user decisions after the guide has been reconciled.

## 1. Gather the input

Figure out what you're guiding the user through. Accept whatever they gave you:

- a pasted list or description in the prompt,
- a reference to a file (TODO.md, an issue, notes) — read it,
- just a goal ("set up this repo", "migrate X to Y") with no explicit list yet.

If the input is missing or too vague to break into steps, ask for it directly rather
than guessing.

## 2. Upfront planning pass

Before starting step 1, turn the raw input into an ordered list of steps and confirm
it with the user. This is a real planning pass, not a rubber stamp:

- Group work by **verifiable outcome** — a step is one unit of work that ends in
  something checkable (a command ran, a file exists, a question got answered), not a
  fixed count of sub-tasks or a time box. Don't over-split into tiny steps; don't
  bundle unrelated outcomes into one step either.
- Before finalizing the plan, scan the live environment for anything already
  running or configured that a step will depend on (a running server, a tunnel,
  an env var already set). That state can change what the "right" answer for a
  step even is — catch it up front instead of discovering it mid-step.
- A step often splits into a part the agent can do itself (a check, a lookup, a
  doc cross-reference) and a part only the user can do (an account action, a
  browser click). Note that split in the step description instead of treating
  every open item as pure "tell the user what to click." Mark the user's part with a
  leading `(user)` and the agent's part with `(agent)` where a step has both.
- Phrase a step that verifies existing behavior against documentation as "do X,
  and fix any doc/behavior mismatch found" — not just "verify X." The check
  itself is rarely the valuable output; a live-test step's real job is usually
  to compare reality against what's documented and correct any gap it finds.
- Keep each step's own fix in that same step by default. Only pool a step's finding
  into a later, shared fix step when you can state why (e.g. two steps' findings need
  the same kind of edit) — write that reason into `GUIDE_ME.md`'s Notes when you do.
  A plan that defers fixes without saying why tends to break the moment one step's
  finding doesn't fit the shape the deferred step was sized for.
- Where the ordering, scope, or intent is ambiguous, ask the user directly to resolve
  it before finalizing the plan — use a structured-choice tool (e.g. `AskUserQuestion`)
  if the agent has one, otherwise ask in plain text. Don't guess silently on decisions
  that are the user's to make.
- Once the step list is settled, write it to `GUIDE_ME.md` (see format below), and
  also mirror it into the agent's own task-tracking tool (e.g. TodoWrite/Tasks) if it
  has one, for live tracking alongside it.
- Show the user the finalized step list before starting step 1.

## 3. Execute one step at a time

For each step, in order:

1. Do the work for that step only — do not start the next step's work (in auto
   mode, independent steps may run together; see [Pace modes](#pace-modes)). If the step
   hands the user a URL, target, or value to act on, verify it live first (it
   resolves, it matches what's documented) rather than reciting it unchecked from a
   checklist or doc — that verification is itself a place real mismatches surface.
2. Update `GUIDE_ME.md` to reflect the result. Separately, update the in-session task
   list too, if the agent has one — this is its own action, not a detail folded into
   the `GUIDE_ME.md` update; skipping it is easy to do silently and easy to miss.
   Run the [lint script](#lint-script) and fix what it finds (report, instead, what
   waits on a [move](#moving-details-out) or a commit), compacting over-limit
   content in this same turn, including in an ongoing programme with no phase
   boundary.
3. Report the concrete result of this step (what happened, what it produced, any
   problems hit) — concisely, no filler.
4. **Stop and wait** (step mode; for auto mode see [Pace modes](#pace-modes)).
   Do not proceed to the next step until the user explicitly
   confirms (e.g. "next", "continue", "looks good") or gives feedback that changes
   the plan. This holds even under a general "keep going without asking" remark in
   chat — the entire point of this skill is that the user sets the pace, and they
   change it only by setting a mode.
   A confirmation such as "done", "erledigt", or "looks good" both closes the
   current step and normally authorizes starting the next open step in the agreed
   order. Do not ask for separate permission merely to proceed. Ask again when the
   next step requires distinct authorization because it is sensitive, destructive,
   externally consequential, or outside the previously agreed scope, or when the
   remaining plan must be revised.
5. If, during a step, you hit a decision only the user can make (not a fact you can
   look up yourself), pause immediately and ask the user directly — with a
   structured-choice tool (e.g. `AskUserQuestion`) if the agent has one — rather than
   guessing and continuing. A useful test: if the decision follows deterministically
   from something the user already told you, decide and state your reasoning instead
   of asking; if it doesn't follow from anything they've already said, ask.
6. If a step's own outcome shows that the remaining plan no longer holds — a later
   step turns out unnecessary, a new one is needed, the order no longer makes sense —
   stop before continuing. Propose the revised step list with your reasoning, and wait
   for the user to confirm before applying it; don't restructure silently just because
   you noticed something. This is separate from #5: #5 is a decision you can't make at
   all, this is a change you *could* just make, but shouldn't without sign-off since it
   alters steps the user already saw and expects. Only steps still **Open** or **In
   progress** are eligible for this kind of revision — a step already marked **Done**
   stays as-is; if a done step turns out wrong, say so and let the user decide whether
   to reopen it rather than rewriting history in `GUIDE_ME.md`.
7. If the user's own report, given while working on the current step, already covers
   a later open step out of order (they explored ahead on their own initiative and it
   produced a real result), credit that step directly instead of asking them to redo
   it "properly" in sequence — then re-thread the remaining open steps around what's
   now known. Free exploration adjacent to the current step is valuable, not a
   deviation to correct back onto the plan.

If the user's feedback changes scope (adds, removes, or reorders tasks), that request
already is the confirmation — update the plan and `GUIDE_ME.md` accordingly before
continuing, no separate approval round needed.

### Pace modes

The user sets the pace; the mode line at the top of `GUIDE_ME.md` records it.

- **Step mode** (default, no mode line needed): every step ends with item 4 above.
- **Auto mode**: only on an explicit user instruction to run the guide without
  confirmation pauses. Record it as a mode line with the date of that instruction and
  the list of what still waits for the user, for example:
  `Mode: auto (user instruction 2026-10-26); waits for the user: commits, pushes,
  outgoing messages, the user's own decisions.`
  When telling the user how to switch, name it "auto". An existing mode line that
  says "autonomous" means auto mode.
  In this mode, after reporting a step's result, continue with the next open step.
  Steps that do not depend on each other may run together or in parallel, and the
  results of several small steps may share one report and one `GUIDE_ME.md` update.
  When a unit of work stops being worth a separate step, merge it into a related
  step. Still stop for anything on the waits-for list, for decisions only the user can make
  (item 5), and for plan revisions that change the agreed scope (item 6); revisions
  inside the agreed scope (order, splitting a step) are applied and reported. If the
  work is delegated to separate sessions, add "run by a coordinator" to the mode line
  and follow the `coordinate` skill.
- The user can switch modes at any time; update the mode line in the same turn.

## 4. Track state in GUIDE_ME.md

Keep `GUIDE_ME.md` in the current working directory as the durable source of truth,
updated after every step (not just at the end; in auto mode, steps finished in
the same turn share one update). Suggested format:

```markdown
# Guide: <short title>

Maintained with the `guide-me` skill. It holds step order, state and pointers;
details live in their owning records. After editing, run the skill's `lint_guide.py`.

Started: <date>

## Done

- [x] Step 1 — <one-line outcome> (<where the details live: commit, doc, issue>)
- [x] Step 2 — <one-line outcome> (<pointer>)

## In progress

- [ ] Step 3 — <what's happening>

## Open

- [ ] Step 4 — <verb and object>
- [ ] Step 5 — <verb and object>

## Notes

- <only what an open step still needs: a decision, a constraint, a pointer>
```

This file is what makes the guide resumable: if the session ends, a later invocation
of this skill in the same directory — a `/guide-me` slash command or whatever else
matches the trigger phrasing in this skill's description — should read it and pick up
exactly where things left off.

### Programme format

Use this format instead when the guide covers open-ended work with several parallel
tracks that outlives many sessions (a product launch, a multi-month migration), or
when the user asks for it:

```markdown
# Guide: <short title>

Maintained with the `guide-me` skill. It holds step order, state and pointers;
details live in their owning records. After editing, run the skill's `lint_guide.py`.

Started: <date> · compacted <date>

Mode: <mode line, see Pace modes>

## Current state (<date>)

- <current fact; derivation command or source + verified YYYY-MM-DD>

## Next steps, in order

1. <step ID>: <verb and object> — order defines priority

## Open user items

- <step ID>: <verb and object of what the user does>

## Track <PREFIX> — <name>

- [ ] <PREFIX>1 — (agent) <one-sentence next action> (<owner record link>)
```

Describe each step once, in its track. `Next steps` orders those steps and `Open
user items` lists those waiting on the user, each entry as the step ID plus a short
verb-and-object label ("OPS3: rotate the deploy key") that carries no state or detail.
Every step belongs to a track; work that fits none gets a track of its own. Priority is position in this single
ordered list, optionally marked `[priority]`; do not add `Priority`, `Proposed
sequence`, or `Resume` sections with a rival state or plan.

#### Step IDs

All tracks number their steps the same way, so that an ID alone names one step and
its topic in chat, in Git history, and in the tracker:

- Each track has its own short prefix in its heading: two to eight capital letters
  that name the topic (`## Track CRAWL — website crawling`).
- A step ID is that prefix plus a number (`CRAWL1`, `CRAWL2`); a sub-step adds a
  dotted number (`CRAWL2.1`). Words such as "Step 3", single letters, bare tracker
  IDs, and prefixes borrowed from another track are not step IDs; a tracker ID goes
  in the step's link.
- Each step and sub-step is its own checkbox line, unindented, in its track. One line
  may cover a range worked as a unit (`CRAWL4–CRAWL6`).
- An ID stays with its step through reordering and compaction and is never reused,
  so gaps are normal. A new step takes the track's next unused number. A step that
  moves to another track takes a new ID there; update every reference in the guide
  and report the old and new ID.
- On resume, bring a guide with other numbering into this scheme once: keep every
  number that is already unique within its track, report the old-to-new mapping, and
  leave dated records outside the guide as written, noting the mapping in the guide
  while they are still cited.

### Keep it current and small

Both formats follow these rules. Every resume and every delegated session reads the
whole file, and a file that only grows soon contradicts itself.

- **Header.** The lines under the title name the skill, its main rule and the lint
  script, as in the formats above, so a session that edits the file without loading
  the skill follows them too. Add them to a guide that lacks them on the next write.
- **Pointers, not copies.** Keep the details in the project's own records (issues,
  docs, tests, Git history) and link to them; the guide holds sequence, state, and
  pointers. Test procedures, measured values, and operating notes belong in the
  project's documentation, not in the guide. Each step is at most one sentence with
  an owner `(user)` / `(agent)` (both if needed), next action, and a link. A reader
  must learn the action without following the link; "see owning details" is not an
  action. Anything
  beyond that — checklists, test procedures, measurements, sub-decisions — belongs
  in the issue, ADR, or other record that owns the work. Move unique details there
  before shortening the guide; preserve constraints and acceptance requirements (see
  [Moving details out](#moving-details-out)).
- **Derive volatile facts.** Commit SHAs, branch positions, versions, deployment
  state, and inventories of worktrees, sessions, or PRs need a read-only derivation
  command (e.g. `git rev-parse --short origin/main`) or a source with an explicit
  `verified YYYY-MM-DD` marker on the state entry. A section's date alone is not
  enough. Prefer a command or link over a copied inventory; regenerate it when
  needed. Keep only active coordination entries required to avoid conflicting work,
  verified on resume and at session start/finish; put large inventories in their
  owning system. Never present an old recorded value as a freshly checked result.
  Leave out that work still awaits its commit or push: Git shows it, and the note
  is wrong after the next commit. Note “uncommitted” only for what stays so on
  purpose, such as local test files, with the reason.
- **One state, updated in place.** The step list (and in the programme format the
  `Current state` section) is the only description of where things stand. When the
  state changes, rewrite it there; never add a second dated state, resume, or
  "proposed sequence" or "priority" section beside it. When new work joins the
  guide, merge its steps into the existing lists.
- **Notes are not a log.** Write a finding to its proper home (the project's docs,
  the step's Done entry, the tracker) in the same update. Notes keep only what an open
  step still needs, and an entry goes when its step is done and the entry is recorded
  elsewhere.
- **Done is one line.** Record a finished step as its outcome in one line plus a
  pointer to where the details live.
- **Fixed size limits.** Keep the whole file at most **100 non-blank lines and
  15,000 UTF-8 bytes**, each step at most **200 characters** on one physical line
  (including its marker and link), and each track at most **15 non-blank lines**
  (heading through the line before the next heading). Put a blank line before and
  after every heading; blank lines cost nothing against the line limits. Do not wrap
  a step to evade its limit. Check on creation, every resume, after every step/update, and at phase
  end. These are fixed limits, not configurable mode-line defaults. In a step-list
  guide, which has no tracks, the file and per-step limits apply and the track limit
  does not; keep each step's detail in its owning record. Per-track limits are
  maxima, not allowances: the file limits still hold when many tracks exist.
- **Compact instead of growing.** When any limit is exceeded, compact in the same turn:
  remove finished items that are recorded durably elsewhere (Git history, a
  closed-issues list, the tracker, the project's docs), and update the `compacted
  <date>` stamp in the header. Compaction removes and shortens; it never changes what
  an item says. A Done entry may shrink to its one-line outcome once its details are
  at the pointer. Anything not yet recorded elsewhere moves to its proper home first
  (as in section 5 and [Moving details out](#moving-details-out)). A note that
  is obsolete and has no proper home is listed for the user to drop, not moved.
  Compare open items before and after (including paused work and unchecked items
  outside step lists); every item must remain or map to a linked owning record.
  If the open work alone (or many tracks together) exceeds the limits, move its full
  descriptions to an owning backlog, or to a review draft if none exists, and retain
  ordered groups, each named by its outcome, and the next actions here. Never drop
  work, scope, dependencies, or user decisions to fit.
- **Merging duplicate states is not a plan revision** when it only renames or
  regroups the same open work (an older step list folded into a newer one). Report
  the mapping. If merging drops or adds work, it is a revision (section 3, item 6).

### Moving details out

Compaction must not leave more text than before. Where details go depends on whether
a record already owns them:

- **An owning record exists** (a tracked file, an issue, a document): make no draft
  and no second copy. If the agent may already write there, move the details.
  Otherwise (the edit needs the user's review or approval) ask once, listing every
  pending move and its destination, and record the question as one entry under `Open
  user items` (or Notes). Until the user answers, the details stay in the guide.
  Report the guide as over limit, with the number of entries still waiting, at each
  resume and update. Work continues meanwhile, and the question is not repeated.
- **No owning record exists**: move the full text to a sibling review-draft file next
  to `GUIDE_ME.md`, point to it from the step, and list it for the user to place. A
  draft holds only text taken out of the guide, without elaboration.

A resume edits only `GUIDE_ME.md` and such drafts; other moves wait as above.

### One writer

Only one session writes a guide at a time. On resume, look for other sessions running
in the same checkout (the agent's session list, if it has one, and active entries in
the guide). If another one may be writing the guide, do not write it: report that,
send your changes to that session or the user, and take over only when the user says
so or that session has verifiably ended. Sessions can start later or be invisible, so
before every write also re-read the file. If it changed since you last read it, apply
your change to the new content; if the two conflict, keep the file as it is and ask.

### Lint script

`scripts/lint_guide.py` in this skill's directory (Python 3.9+, standard library
only, read-only) checks the size limits, heading spacing, wrapped steps, track headings and step
IDs, open entries that do not name their action, Git status wording such as “pushed” or
“merged”, missing link targets and, for a tracked guide, link
targets its commit would miss:

```sh
python3 SKILL_DIR/scripts/lint_guide.py GUIDE_ME.md
```

Add `--tracked` when the user has decided to track a guide not yet added to Git. Run
it on creation, on resume, and after every update. Name the files on its `commit with
the guide` line whenever you propose or report the guide's commit; committing them
still needs the user's usual approval. Fix an ignored target by moving the content or
changing the link. A clean result does not show that the guide is true or its labels
clear: the resume check still applies. If the script or Python is unavailable, check
the same rules by hand and say so.

**Keep it out of version control by default.** `GUIDE_ME.md` is session scratch
state, not a repo artifact — it's easy to sweep into an unrelated commit via
`git add -A`/`git commit -a` without anyone meaning to track it. The first time this
skill creates `GUIDE_ME.md` in a directory under git version control, check whether
it's already ignored; if not, exclude it locally (e.g. append `GUIDE_ME.md` to
`.git/info/exclude` — a local, uncommitted ignore list, not the tracked
`.gitignore`) rather than leave it exposed. Skip this if it's already ignored, the
directory isn't under version control, or the user has said they want this
particular file tracked.

## 5. Finishing

When every step is done, mark `GUIDE_ME.md` as complete (all items checked, a closing
note) and report a short summary of what was accomplished.

Before asking what to do with the file, actively check whether anything in it isn't
already captured in its proper place outside `GUIDE_ME.md` — a fix belongs in the
file it changed, a decision in the target repo's own docs or issue tracker, a
result in whatever record convention that repo uses. Go through the Notes and each
step's findings one by one; for anything not yet durable elsewhere, either move it
there now or flag it to the user and ask where it belongs. Content that belongs
nowhere in the target repo (e.g. an observation about this skill's own process) goes
to the user directly, not left stranded in the file.

Once nothing of value is orphaned in it, remove `GUIDE_ME.md` by default — it was
progress-tracking scratch state, not a record worth keeping for its own sake once
everything it held has a proper home. Keep it only if the user explicitly wants a
resumable record on disk regardless (e.g. the guide isn't actually finished, just
paused), or asks to keep it. If they want it kept **and** shared with others (not
just left on disk for themselves), that means actually tracking it — say so and let
them decide, since the default above keeps it locally excluded.

A programme guide that the user tracks as a durable coordination overview is not
removed when one phase ends: compact it, and finish it as above only when the whole
programme is done.

## Definition of done

- [ ] `GUIDE_ME.md` exists and reflects the current plan and state, updated after
      every step (not reconstructed only at the end).
- [ ] `GUIDE_ME.md` describes the state once and consistently: its current state,
      step lists, and open items agree; Done entries are one line with a pointer;
      Notes hold only what open steps need; priorities use the single ordered list.
- [ ] On resume, dated/derivable state and open-step records were rechecked before
      any summary or question; lint results and factual corrections were reported,
      with overdue items and inaccessible sources explicitly identified.
- [ ] After creation, resume, and each update, the lint script (or a stated manual
      check) was run, and the guide meets the 100-non-blank-line / 15,000-byte,
      200-character-step, and 15-line-track limits, or is reported as over limit with
      the count of entries awaiting the user's answer on a move to their owner.
      Compaction preserves every open item directly or through a mapped owning record,
      and no draft duplicates an existing owner. Step details live
      with their owner, and volatile state has a derivation or verification marker
      or is explicitly unverified with the outstanding source check named.
- [ ] In the programme format, every step sits in a track and carries a unique ID
      with that track's prefix; existing IDs were kept, and any renumbering was
      reported as an old-to-new mapping.
- [ ] Every open step, next step, and open user item names its action without
      following a link; for a tracked guide, link targets its commit would miss were
      named.
- [ ] Only one session wrote the guide: other running sessions were checked on resume,
      and the file was re-read before each write.
- [ ] In a git-versioned directory, `GUIDE_ME.md` is excluded from accidental
      commits (already ignored, newly excluded, or the user explicitly chose to
      track it).
- [ ] The in-session task list (if the agent has one) reflects the current step list
      and state — checked separately from `GUIDE_ME.md`, not assumed to follow from it.
- [ ] Every step was reported with its concrete result before moving on. The guide
      waited for explicit user confirmation where required; that confirmation also
      authorized starting the next agreed open step without a redundant permission
      question, unless that step required distinct authorization.
- [ ] In step mode, no step's work started before the user confirmed the previous
      one, except where the user's own feedback changed the plan. In auto mode,
      a dated mode line records the user's instruction and what waits for the user,
      and nothing on that list was done without the user's approval.
- [ ] Any mid-execution plan revision — whether from user feedback or from something
      discovered during a step — was reflected in `GUIDE_ME.md`; revisions the agent
      itself proposed (not requested by the user) were confirmed before being applied,
      and no step already marked **Done** was silently rewritten (compaction removes
      finished items only after they are recorded elsewhere).
- [ ] At finishing: `GUIDE_ME.md` is marked complete, a summary was reported, its
      content was checked against where it's actually captured elsewhere (with any
      orphaned finding moved or flagged), and the file was removed unless the user
      chose to keep it or it is a tracked programme guide that continues.
