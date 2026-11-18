# Task workflow

## Ownership and scope

Read the relevant task, overview, dependencies and directional related context.
Consult the completion list only for targeted ID resolution. Use the existing
overview that owns the outcome. Create a separate project for genuinely distinct
multi-task work; place isolated work in the configured collection project.

An overview is a signpost: target, scope boundaries, dependencies and durable-source
links. Tasks hold implementation details. Decisions and reusable facts receive their
own source of truth. Keep prose about current behavior in the present tense; dated
comments, closure outcomes and Git carry history. Record useful findings, decisions
and handoffs in comments rather than a session log.

## Task format

```markdown
---
id: beschattung-01
dependencies: []
related: []
recurrence: null
---

# Compare installation offers

Describe the desired outcome in one to three sentences.

## Acceptance

Describe observable criteria that establish completion.
```

Use the project's language for headings and content. The title is the only task
title; directory determines state. Filenames start with the immutable ID followed
by a hyphen and slug. IDs are lowercase keys followed by a hyphen and integer.
The four frontmatter keys are required. Optional `owner` and quoted `due`
(`YYYY-MM` or `YYYY-MM-DD`) support responsibilities and deadlines. A date alone
never authorizes external action or starts an automation.

Dependencies require completion; related IDs provide non-blocking context. Lists
contain unique IDs, exclude self-references and do not overlap. A dependency on a
discarded task must be removed or replaced with the actual prerequisite. Detect
dependency cycles before starting work. Preserve IDs across moves and consolidation;
use overview aliases when an absorbed prefix still has active or archived tasks.

## Development profile

Place a `## Commit Message` block after the short description, with a subject
`type(project): imperative outcome [task-id]` and concrete implementation bullets.
Backlog bullets may be placeholders; align the block with actual scope during work.
Acceptance and optional details follow; comments come last. Read language-equivalent
headings as appropriate. Record implementation commit and relevant verification.
Commit creation, review, branch and push rules come exclusively from the project.

Move a task into the active bucket before substantive work. Compact closure requires
the current complete task text to exist in Git before deletion; therefore record
implementation with the active task and propose closure in a separate commit.
Pending shared acceptance keeps the task open, according to project-specific gates.

## Recurrence

```yaml
recurrence:
  interval: P3M
  due: "2027-01"
```

Use a positive calendar-month interval and a quoted month or date. Completion closes
one execution and creates a successor with a fresh ID, the same criteria and an
appropriately updated dependency context. Add the interval to the scheduled due
period, clamping an exact day to the last valid day of the destination month. Keep
an overdue successor visible; skipping executions requires a user decision.

## Closure

Verify acceptance and distinguish `completed` from `discarded`. Transfer lasting
knowledge and evidence to their owners, link decisions, create follow-up tasks and
recurring successors, then close. Recheck affected relationships and overview scope.

For **compact closure**, add exactly one table row per ID to the configured registry:
ID, resolution, concise lasting outcome, durable reference (`—` if code or the
absence of follow-up fully represents the result). The four configured column
headings permit local language. Verify Git contains the exact task bytes before
deleting it. Remove an empty tracker overview when configured. Preserve source
facts and retention obligations outside the deleted task.

For **archive closure**, move the task to the closed bucket with its body and evidence
intact and add frontmatter:

```yaml
closure:
  resolution: completed
  outcome: Comparable offers are available for the selected installation scope.
  references: [comparison.md]
```

The archived file registers its ID permanently. A discarded task uses the same
structure with its reason as outcome. Keep an overview with archived tasks. Archive
closure requires no Git. A closure file is a record, not permission to discard its
evidence. Run the validator after every structural or metadata change.
