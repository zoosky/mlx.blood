---
title: "Sampling"
uid: 01a2c269-6a87-715b-b959-38fa8ee972e0
alias: "f007"
state: "proposed"
priority: "medium"
complexity: "low"
epic: "e001"
date: 2026-12-29
lead: "Draw the next token by its probability, as the makers of the model intend."
dependencies: ["f002"]
acceptance:
  - text: "`--temp T` and `--top-p P` choose how freely tokens are drawn. `--temp 0` gives the same tokens as today."
    done: false
  - text: "The same `--seed` gives the same answer twice."
    done: false
  - text: "Over many draws from fixed logits, the tokens come as often as their probabilities say. A unit test checks this without the model."
    done: false
  - text: "The speed stays within 2% of the greedy choice."
    done: false
file_refs: ["src/chat.blood", "src/main.blood"]
related: ["e001"]
---

## Overview

`chat` always takes the most likely token. `generation_config.json` of the model asks for drawing with temperature 1. Greedy text is good for checks, because it can be compared, but it is the same each time and can fall into loops.

## What is known

- The file names no top-p or top-k, so the defaults of the model are temperature 1 and all tokens.
- `src/sampler.blood` of llama.blood has a sampler in Blood under the MIT license.
- `check` and `generate` stay greedy.

## Open questions

- Is the default of `chat` then the temperature 1 of the model, or 0 as today?
- Drawing on the GPU, or on the CPU from the 200,058 logits? The latter needs a copy of 800 KB per token.
