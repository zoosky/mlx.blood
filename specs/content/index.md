---
title: mlx.blood
template: docs
# The tracker model gives the page the Live counts of all sections.
model: tracker
menu:
  visible: false
  order: 1
---

mlx.blood runs Inkling 2 Mini on Apple Silicon. The model is written in Blood as array operations, and MLX runs them on the GPU through its C API. These pages hold what a person or an agent needs to know before changing the code.

## Start here

1. [The model](/model): what the code computes, and the details that are easy to get wrong.
2. [E001](/epics/e001-inkling-2-mini-on-mlx): the goal and the order of the work.
3. [F001](/features/f001-forward-pass): what works, how it was measured, and what is not verified.

| Section | Holds | File name |
| --- | --- | --- |
| [Decisions](/decisions) | Architectural Decision Records (MADR 4) | `NNNN-slug.md` |
| [Epics](/epics) | Work streams that group features | `eNNN-slug.md` |
| [Features](/features) | Work items with acceptance criteria | `fNNN-slug.md` |
| [Bugs](/bugs) | Defects and their fix status | `bNNN-slug.md` |
| [Glossary](/glossary) | One name for each concept | `gNNN-term.md` |

Write the spec first, then build from it. When the work is done, put the commands, the numbers, and what is not verified into the page. `accent validate` in `specs/` checks the pages.

## Add a page

Run `accent new` in `specs/`. It takes the next free number and fills in the fields of the page type:

```sh
accent new --path content/features feature "Sampling"
accent new --path content/bugs bug "Prompt of one token fails"
accent new --path content/decisions decision "Copy the tokenizer"
accent new --path content/epics epic "Vision"
accent new --path content/glossary/terms glossary "Kernel" --field definition="A function that runs on the GPU."
```

`--dry-run` shows the page without writing it, `--field key=value` sets a field, and `accent new --help` lists the rest. Check the defaults afterwards: a new feature or bug starts with the priority `critical`. Delete the `# Title` line in the body, because the site already shows the title.

## Status of the specs

Counted from the `state` field of each spec when the page renders.

{% spec-summary rows=[{model: "feature", title: "Features", href: "/features"}, {model: "epic", title: "Epics", href: "/epics"}, {model: "bug", title: "Bugs", href: "/bugs"}, {model: "decision", title: "Decisions", href: "/decisions"}] /%}
