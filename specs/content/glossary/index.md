---
title: Glossary
template: glossary-index
menu:
  visible: true
  order: 6
---

The glossary fixes one name per concept, so specs, tests and code all use the same word.

Each term is its own page in the `terms/` folder, validated by the `glossary` document model: the page title is the **Term**, the `definition` field is the **Definition**, and the `avoid` field lists the synonyms to avoid. The cards above are built from those pages.

## How to add a term

Run this in `specs/`. It creates `content/glossary/terms/gNNN-<term-in-kebab-case>.md` with the next free id:

```sh
accent new --path content/glossary/terms glossary "Visit" --field definition="One run of a layer for a token."
```

Add `--dry-run` to see the page first. `accent new --help` lists all options. Delete the `# Title` line in the body, because the site already shows the title. The page then looks like this, plus a `uid`:

```markdown
---
title: Pass
definition: One of the 3 runs through layers 6 to 17.
avoid: [Iteration]
related: [g001-visit]
---

Optional notes that do not fit the definition.
```

- **Term (`title`)**: the preferred name, singular. One page per concept; never define a term twice.
- **`definition`** (required): one or two sentences that tell this concept apart from its neighbours. It never uses a word of any Avoid list.
- **`avoid`** (optional): synonyms that must not be used for this concept. List a word only when it would be ambiguous or misleading. Never list a word the specs need in another sense.
- **`related`** (optional): file names, without `.md`, of terms a reader should also know, for example `g001-visit`. The id of a term never changes and is never reused.
- **Notes**: no references to the other specs. A term stays true when those pages change; links to other terms and to public sources are fine.

Leave out generic words such as system, data or user interface.
