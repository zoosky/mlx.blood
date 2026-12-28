---
title: Features
template: docs
# The tracker model gives the page the Live counts of its section, and the
# section navigation pins it above the Open and Done tabs.
model: tracker
menu:
  visible: true
  order: 4
---

Feature specifications: the work items for implementation. Each feature is
one task with a scope and acceptance criteria that can be built alone, after
its dependencies.

Files are named `fNNN-slug.md`.

The tables come from the frontmatter of each spec: its `state` and
`priority`. Do not edit them here; set the fields in the spec.

## Open

{% spec-table model="feature" states=["proposed", "open", "in_progress"] empty="No open features." /%}

## Done

{% spec-table model="feature" states=["done", "resolved", "superseded", "historical", "reference"] empty="No done features yet." /%}
