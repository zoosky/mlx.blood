---
title: Epics
template: docs
# The tracker model gives the page the Live counts of its section, and the
# section navigation pins it above the Open and Done tabs.
model: tracker
menu:
  visible: true
  order: 3
---

Work streams that group related features and bugs. Each epic frames a
problem, a target, and the features that get there. A feature joins an epic
with `epic: eNNN` in its frontmatter, and the epic page counts its features.

Files are named `eNNN-slug.md`.

The tables come from the frontmatter of each page: its `state`, its
`short_title` or title, and its `lead`. Do not edit them here; set the fields
in the page.

## Open

{% spec-table model="epic" states=["draft", "proposed", "in_progress"] empty="No open epics." /%}

## Done

{% spec-table model="epic" states=["done", "resolved", "superseded", "historical"] empty="No done epics yet." /%}
