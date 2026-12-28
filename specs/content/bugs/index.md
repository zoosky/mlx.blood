---
title: Bugs
template: docs
# The tracker model gives the page the Live counts of its section, and the
# section navigation pins it above the Open and Done tabs.
model: tracker
menu:
  visible: true
  order: 5
---

Bugs to fix and bugs that were fixed: the symptom, the steps to reproduce,
and the status of the fix.

Files are named `bNNN-slug.md`.

The tables come from the frontmatter of each page: its `state`, its
`short_title` or title, and its `lead`. Do not edit them here; set the fields
in the page.

## Open

{% spec-table model="bug" states=["open", "in_progress"] empty="No open bugs." /%}

## Closed

{% spec-table model="bug" states=["done", "resolved", "superseded", "historical"] empty="No closed bugs yet." /%}
