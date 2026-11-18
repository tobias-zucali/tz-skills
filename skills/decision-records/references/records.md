# Decision record contract

## General decisions

Create a record when a choice has lasting coordination value: future participants
need to understand what was agreed and why. Routine actions belong in their task.
Use the configured path and language. Allocate the highest numbered filename plus
one, starting at `0001-slug.md`; preserve existing identifiers. For the ADR profile,
refer to records as ADR-NNNN. General records can use their title and number.

```markdown
# Short decision title

Status: proposed

Decision: State the question, choice and main rationale in one to three sentences.

## Alternatives

Name plausible alternatives and the decisive trade-off.

## Evidence

Link relevant sources with the fundstelle or section needed to verify them.
```

Translate labels to the project's language while retaining machine status values.
Use `proposed`, `accepted`, `rejected`, `deprecated`, or `superseded by` / `superseded
in part by` with a link to the successor. Status sits directly below the title.
Implementation progress is a task state, not a decision status. Record the decision
owner when authority is not clear from project context. Optional sections describe
durable context, non-obvious consequences or concrete reassessment triggers.

Keep the statement applicable to a first-time reader and in the present tense.
Store research history, completed migrations and test logs in their own sources.
Link evidence; avoid duplicating requirements or inventories. Domain-specific
retention requirements take precedence over general concision preferences.

## Architecture decisions

Create an ADR only when all three criteria hold:

1. Changing the choice has a noticeable reversal cost.
2. A later reader would reasonably ask why the design takes this form.
3. Genuine alternatives involve a trade-off.

Otherwise use the task, code, research or reference documentation. The general
decision profile uses coordination value rather than this architecture threshold.

For ADRs, keep about 400 words as an upper guideline. Use optional Context,
Alternatives considered, Consequences and Reassess when sections only when they help
future decisions. Issue/commit IDs, phase histories and open follow-up lists belong
in their owning records. A changing platform fact links to dated research when needed.

The architecture threshold and concise format are adapted from Matt Pocock's
[domain-modeling](https://github.com/mattpocock/skills/tree/c55ee46073ed923f86ce59a5eb3b6d895095d1b7/skills/engineering/domain-modeling).
This contract is self-contained; that skill is not a runtime dependency.
