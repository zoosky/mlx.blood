---
title: "Speed"
uid: 01a2bea9-3331-7797-8519-9b3dd80a7d76
alias: "f004"
state: "proposed"
priority: "high"
complexity: "high"
epic: "e001"
date: 2026-12-28
lead: "Find where the time of a token goes, then remove the largest part."
dependencies: ["f003"]
acceptance:
  - text: "A measurement splits the time of one token between attention, experts, the output head, and the building of the graph."
    done: false
  - text: "The largest part is reduced, with the tokens per second before and after in this page."
    done: false
  - text: "The checks of F003 pass."
    done: false
file_refs: ["src/model.blood", "src/mlx_shim.c"]
related: ["e001"]
---

## Overview

9 to 11 tokens per second, against 42 to 69 in Ollama on the same machine and the same MLX backend. In a sample of 2 seconds, about 85% of the time was spent waiting for the GPU. No target is set until the measurement exists.

## Candidates, none measured

- The dense matrices are kept as float32 instead of the bfloat16 of the file. That doubles what the GPU reads for them, 1.8 GB per token for the output head alone.
- Keys and values are copied into a new array for every token and every visit.
- Each step builds its graph anew. MLX can compile a graph once and reuse it.
- Many small operations stand where MLX has one fused operation, for example for normalization.
- Rounding to bfloat16 and back is two operations each time.

## Also open

- Some runs were much slower, 1.5 to 6 tokens per second, and the cause was not isolated. Settle this first, or measurements cannot be trusted. Ollama had the same model loaded at the time.
- Does Ollama use the drafter of the model? If so, its number is not the right comparison for a plain decode.
