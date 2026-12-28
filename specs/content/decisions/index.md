---
title: Decisions
template: docs
# The tracker model gives the page the Live counts of its section, and the
# section navigation pins it above the Open and Done tabs.
model: tracker
menu:
  visible: true
  order: 2
---

Architectural Decision Records (ADRs). Each record captures the context and
problem, the options considered, and the chosen outcome with its consequences,
so the reason for a design choice stays on record.

## Format

The records follow the **MADR 4** standard (<https://adr.github.io/madr/>):
*Context and Problem Statement, Decision Drivers, Considered Options, Decision
Outcome (Consequences, Confirmation), Pros and Cons of the Options, More
Information*. The `state` field carries the MADR `status`, because Accent
keeps the built-in `status` for the publish state of the page. See
`models/decision.yaml` for the fields.

Files are named `NNNN-slug.md` (4-digit number + slug).

The tables come from the frontmatter of each page: its `state`, its
`short_title` or title, and its `lead`. Do not edit them here; set the fields
in the page.

## Open

{% spec-table model="decision" states=["proposed"] empty="No open decisions." /%}

## Decided

{% spec-table model="decision" states=["accepted", "rejected", "deprecated", "superseded", "historical"] empty="No decided decisions yet." /%}
