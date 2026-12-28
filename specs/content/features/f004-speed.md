---
title: "Speed"
uid: 01a2bea9-3331-7797-8519-9b3dd80a7d76
alias: "f004"
state: "in_progress"
priority: "high"
complexity: "high"
epic: "e001"
date: 2026-12-28
lead: "Find where the time of a token goes, then remove the largest part."
dependencies: ["f003"]
acceptance:
  - text: "A measurement splits the time of one token between attention, experts, the output head, and the building of the graph."
    done: true
  - text: "The largest part is reduced, with the tokens per second before and after in this page."
    done: true
  - text: "The checks of F003 pass."
    done: false
file_refs: ["src/model.blood", "src/mlx_shim.c", "src/quant.blood", "src/quant_tests.blood"]
related: ["e001"]
---

## Overview

The first version made 9 to 11 tokens per second, against 42 to 69 in Ollama on the same machine and the same MLX backend. The large matrix products are not the reason. The model was written as thousands of small GPU operations per token, and each has a cost of its own.

| Step | Tokens per second | Date |
| --- | --- | --- |
| First version | 8.8 to 10.1 | 2026-12-28 |
| 1. Quantization of the expert inputs as one Metal function | 14.1 to 14.7 | 2026-12-28 |

Both rows are 3 runs each, in turn, with 59 tokens after a prompt of 19 (`./mlx-blood generate M check/ids/p0.json 60`).

## Where the time went

One token in the first version, all 48 visits together. Each part ran alone, the best of 10 runs.

| Part | GPU | Building the graph | Of the GPU time, large products |
| --- | --- | --- | --- |
| Experts | 30.5 ms | 4.9 ms | 3.3 ms |
| Attention | 19.2 ms | 2.0 ms | 5.4 ms, without the last projection |
| Depth mix, 2 per visit | 11.0 ms | 1.6 ms | none |
| Output head | 2.7 ms | 0.1 ms | 2.7 ms |

- Without the quantization of their inputs the experts took 8.4 ms, so it cost about 22 ms.
- The parts do not add up to the 95 to 100 ms of a token. The convolutions and the messages of the loop were not measured.
- The large products alone would allow about 75 tokens per second. That is a ceiling, not a target.
- The numbers come from temporary code that is not in the repository. A Rust build used several CPU cores meanwhile.

## Step 1: quantization of the expert inputs

`src/quant.blood` has a Metal function for each format, and the shim got one general call for such functions (`mp_kernel`). A generation is now as fast as in `plain` mode, which does not quantize at all (15.1).

The old form was dozens of array operations. It multiplied and added in another order than the CUDA kernels, and that order decides near ties between the two scales of a block. The new one follows the kernels.

| Check | Result |
| --- | --- |
| `blood test`, against the same rules as array operations | Equal in every bit, 24 seeds for each format |
| `check/quant.py` with `kernel`, against `fouroversix` | NVFP4: 220 of 1,900,800 blocks differ, all with equal errors. MXFP8: no difference |
| Mean KL to the reference on the 5 sequences | 0.0052, before 0.0101 |
| Same first choice as the reference | 157 of 160, before 156 |
| The 5 prompts against Ollama, 32 tokens | **1 is the same, before 3** |

The last line is worse and the others are better. The prompts part where Ollama's first choice leads by 0.14 to 0.65 in log probability, and the program differs from itself in 6 of 160 first choices, before and after. So the number of equal prompts depends on chance here. That the new order is the better one rests on the CUDA code, not on this count.

## Next

1. The depth mix as one Metal function, or with the built-in RMS norm of MLX.
2. The small operations of attention. MLX has compiled graphs and a built-in attention, but the sink and the position bias may not fit the latter.
3. Dense matrices in bfloat16 instead of float32. Not measured: the attempt also converted the weights every time.
4. Keys and values are copied into a new array for every token and every visit.

## Also open

- Some runs are much slower, down to 1.5 tokens per second. It happened while other programs used the CPU, which fits, but was not proven.
- Does Ollama use the drafter of the model, and does it quantize the inputs of the experts? Without both answers its number is not a clean comparison.
