---
title: "Contexts beyond 8,192 tokens"
uid: 01a2bea9-333a-7069-a981-d3de35e976c8
alias: "f005"
state: "done"
priority: "medium"
complexity: "medium"
epic: "e001"
date: 2026-12-28
lead: "Check the part of the attention that only long contexts reach, and measure memory."
dependencies: ["f001"]
acceptance:
  - text: "A prompt of more than 8,192 tokens agrees with a reference within the noise floor on both sides of that position."
    done: true
  - text: "Memory and speed are recorded at 8,000, 32,000, and 128,000 tokens, or the page says at which length it stops working."
    done: true
file_refs: ["src/attn.blood", "src/array.blood", "src/check.blood", "check/ref_long.py", "check/floor.py", "check/long.bin"]
related: ["e001"]
---

## Overview

From position 8,192 on, FULL layers multiply their queries and position vectors by `1 + 0.1 * ln((position + 1) / 8192)`. Before this, only a unit test had reached that. Now a question and its answer can have 128,000 tokens in `chat`. The model itself allows 1,048,576, and llama.blood 163,840.

## Against the reference

`check/ref_long.py` runs `transformers` on the GPU, in steps of 512 tokens over its caches. For the text of 1,294 tokens it differs from the run on the CPU by 0.0269, which is the noise floor there (0.0268). So it can stand in for it.

The text is the documentation of llama.blood, 20,480 tokens. The measure is that of [F003](/features/f003-fast-checks), without the quantization of the expert inputs.

| Positions | mlx-blood | Reference, disturbed slightly | mlx-blood without the formula |
| --- | --- | --- | --- |
| 0 to 8,191 | 0.0267 | 0.0249 | 0.0267 |
| 8,192 to 20,479 | 0.0175 | 0.0182 | 0.0215 |

Before 8,192 the program is 7% above the one run of the noise floor, as it was with the shorter text (0.0283 against 0.0268). After it, it is below. The last column shows that the comparison notices when the formula is missing.

`./mlx-blood compare $M check/long.bin plain` repeats the last 4,096 positions in 45 seconds, see `check/README.md`.

## Speed and memory

On an M3 Ultra with 96 GB. Memory is the peak footprint of the process.

| Prompt | Reading it | Tokens per second after it | Memory |
| --- | --- | --- | --- |
| 8,000 | 8.3 s | 41 | 25.0 GB |
| 32,000 | 46.6 s | 33 | 28.3 GB |
| 127,950 | 565 s | 18 | 41.4 GB |

In the last one, a sentence about the cat of a lighthouse keeper stood after the first tenth of the text. Asked for its name at the end, the model gave it.

## A flaw that this found

MLX keeps freed buffers to use them again. Every step of a long prompt needs slightly larger ones, so the old ones piled up: 34.8 GB instead of 25.0 after 8,000 tokens, and with 128,000 the free memory of the machine fell to 8% before the run was stopped. `mlx_open` now limits them to 1 GB, at the same speed. The peak that `generate` prints does not include them.

## Not verified

- Positions from 20,480 on against a reference. It needs more memory than is free next to other programs.
- With the quantization of the expert inputs, there is no reference at any length.

## Left for later

Reading 128,000 tokens takes over 9 minutes, because every step computes all scores of the FULL layers in one piece. Their share grows with the square of the length.
