---
name: record-decision
description: Document, reassess, or supersede consequential project decisions with reasons, alternatives and evidence. Use when the user wants to record, revisit or replace a decision, for organizational or purchasing choices and architecture decision records; keep accounting and other domain-owned decisions in their specialist systems.
---

# Record decision

Read project agent instructions and the named workflow YAML. They determine
language, decision profile, storage and domain-owned sources. Locate related
decisions before researching; read their rationale and check whether it still holds.
If no workflow YAML is configured, use explicit project rules for profile and path;
settle only unresolved choices with the user. This skill can operate on its own; the `decisions` block of that YAML
(schema in the track-tasks skill, `references/setup.md`) is its only dependency.
Existing records are current choices, not immunity from reassessment. If a proposal
conflicts with one, name the conflict and supporting evidence explicitly.

## Select the record

Read [the record contract](references/records.md). Use the general profile for a
choice with lasting coordination value: procurement, organization or operating
policy. Use the ADR profile only when all three architecture criteria apply.
Keep requirements, comparisons, tests and implementation work in their own sources.
A comparison with no selected alternative remains research or a proposed decision.

Route accounting corrections and model inputs to their existing specialist system.
A technical decision about the financial application can be an ADR; a profit split
is a financial record. Link to existing evidence rather than copying it.

## Write or reassess

Confirm the decision's actual authority from user instructions and project rules.
An agent's recommendation is `proposed`; use `accepted` only for an authorized
choice. Use current evidence for changing external facts, citing primary sources.
Write the short record in the configured location, allocating the next free number.
For `{project}` locations, use the owning project's directory under the task root.
Apply the common format to new records and records being substantively revised;
preserve unrelated existing documents. Show the diff or resulting record.

When superseding a choice, link predecessor and successor and preserve the original
choice and primary rationale. Keep operational instructions at their current source
of truth. Record unresolved implementation work as tasks, following track-tasks
when available; do not maintain an extra task list in the decision.

## Definition of done

- [ ] The record type, language, owner and location follow project configuration.
- [ ] The choice, rationale, plausible alternatives and relevant evidence are explicit.
- [ ] Status reflects actual authority; unresolved choices remain proposed.
- [ ] Affected existing decisions are checked and conflicts or supersession are linked.
- [ ] Requirements, operational facts and tasks retain their own sources of truth.
