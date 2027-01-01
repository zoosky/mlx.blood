---
title: "Speed"
uid: 01a2bea9-3331-7797-8519-9b3dd80a7d76
alias: "f004"
state: "done"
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
    done: true
file_refs: ["src/model.blood", "src/mlx_shim.c", "src/quant.blood", "src/quant_tests.blood", "src/mix.blood", "src/mix_tests.blood", "src/attn.blood", "src/attn_tests.blood", "src/experts.blood", "src/experts_tests.blood", "check/gpu_time.m", "check/gpu_time.py"]
related: ["e001"]
---

## Overview

The first version made 9 to 11 tokens per second, against 42 to 69 in Ollama on the same machine and the same MLX backend. The large matrix products are not the reason. The model was written as thousands of small GPU operations per token, and each has a cost of its own.

| Step | Tokens per second | Date |
| --- | --- | --- |
| First version | 8.8 to 10.1 | 2026-12-28 |
| 1. Quantization of the expert inputs as one Metal function | 14.1 to 14.7 | 2026-12-28 |
| 2. Mix, norm, and blend as Metal functions | 20.5 to 21.4 | 2026-12-29 |
| 3. Attention and convolutions as Metal functions | 28.0 | 2026-12-29 |
| 4. The rest of the experts as Metal functions | 30.0 to 30.5 | 2026-12-29 |
| 5. Large matrices by rows and in bfloat16 | 42.0 to 44.0 | 2026-12-29 |
| 6. Controllers in one batch | 43.7 to 45.5 | 2026-12-29 |
| 7. Prompts: tokens with the same expert share its matrix | Unchanged, but a prompt is read 3 times as fast | 2026-12-29 |
| 8. Attention over long texts | 45.3 to 45.4, and 41 instead of 32 after 5,000 tokens | 2026-12-29 |

Every row is 3 runs, each in turn with the build before, with 59 tokens after a prompt of 19 (`./mlx-blood generate M check/ids/p0.json 60`).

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

## Step 2: the mix of finished blocks

`src/mix.blood` has four Metal functions: the depth mix of any number of blocks, the RMS norm with its weight, the pair of norms that goes into a controller, and the blend with a message. A mix of 4 blocks was about 50 operations and is now 1. The blend of the looped visits was not in the measurement above, but it has the same form, so it changed too. An input that q, k, and v share is also computed once instead of three times.

In the runs in turn, step 1 made 14.4 to 15.3 tokens per second and step 2 20.5 to 21.4. The effect of the single functions was not measured.

| Check | Step 2 | Step 1 |
| --- | --- | --- |
| `blood test`, against the array operations, 8 seeds | Off by less than 2e-6 of the largest value | |
| `plain` on the 5 sequences: mean KL to the reference | 0.0015 | 0.0010 |
| `plain`: same first choice as the reference | 158 of 160 | 160 of 160 |
| Quantized: mean KL to the reference | 0.0054 | 0.0052 |
| Quantized: same first choice | 156 of 160 | 157 of 160 |
| Quantized, token by token against one step: mean KL | 0.0108 | 0.0065 |
| Quantized, token by token against one step: same first choice | 154 of 160 | 154 of 160 |
| 1,294 tokens in `plain`: mean KL to the reference | 0.38 | 0.46 |
| 1,294 tokens in `plain`: same first choice | 1,140 | 1,118 |
| The 5 prompts against Ollama, 32 tokens | 2 are the same | 1 is the same |

The short sequences are slightly worse and the long one is better. A trace of 19 tokens shows how such differences begin. The two builds are nearly equal until one token of visit 1 gets another expert, at a close choice of the 8th. The build before had such a swap too, at another token.

## Step 3: attention

`src/attn.blood` has attention and the convolutions. The large products stay with MLX, and Metal functions do what stands between them.

- The matrices of the queries, the relative positions, the gates, and the sinks have the same input, so they are one matrix and one product.
- One function each clips the queries, clips the relative positions, makes keys or values with their convolution, turns scores into weights with the softmax and the sink, and applies the gate.
- The 3 query heads of a key head share one product with its keys. Before, the keys and values were copied 3 times.
- A Metal function can round to bfloat16 itself, with `rounded(x)` from the shim. It stands for two operations that ran after nearly every step, also in the functions of step 2. `precise` turns it off there too.

In the runs in turn, step 2 made 21.9 to 22.1 tokens per second and step 3 28.0.

| Check | Step 3 | Step 2 |
| --- | --- | --- |
| `blood test`, without rounding, 8 seeds, also past the end of the window | Off by less than 1e-5 of the largest value | |
| Attention of every visit alone, without rounding, against the reference | Equal to 5 decimals in all 48 | The same |
| `plain` on the 5 sequences: mean KL to the reference | 0.0011 | 0.0015 |
| `plain`: same first choice as the reference | 159 of 160 | 158 of 160 |
| Quantized: mean KL to the reference | 0.0071 | 0.0054 |
| Quantized: same first choice | 155 of 160 | 156 of 160 |
| Quantized, token by token against one step: same first choice | 156 of 160 | 154 of 160 |
| 1,294 tokens in `plain`: mean KL to the reference | 0.42 | 0.38 |
| 1,294 tokens in `plain`: same first choice | 1,136 | 1,140 |
| The 5 prompts against Ollama, 32 tokens | 1 is the same | 2 are the same |

The reference does not quantize the inputs of the experts, so the quantized rows contain that difference as well. Their mean went up in each of the steps 2 and 3, from 0.0052 to 0.0071, while the checks without quantization show no trend. Rounding explains it, but there is no reference for the whole quantized model to prove that.

## Step 4: the rest of the experts

`src/experts.blood` has one Metal function each for the choice of the 8 experts with their weights, the activation, the sum, and the largest size of a row. In a tie the expert with the lower number wins, as in the CUDA kernels.

In the runs in turn, step 3 made 27.6 to 27.9 tokens per second and step 4 30.0 to 30.5. That is a smaller gain than those before.

| Check | Step 4 | Step 3 |
| --- | --- | --- |
| `blood test`, 8 seeds: the choice of the experts | Equal, and the weights off by less than 2e-6 | |
| `blood test`, 8 seeds, without rounding: activation and sum | Off by less than 3e-6 of the largest value | |
| Experts of every visit alone, without rounding, against the reference: median error | 0.00336 | 0.00336 |
| `plain` on the 5 sequences: mean KL to the reference | 0.0011 | 0.0011 |
| `plain`: same first choice as the reference | 160 of 160 | 159 of 160 |
| Quantized: mean KL to the reference | 0.0068 | 0.0071 |
| Quantized: same first choice | 155 of 160 | 155 of 160 |
| Quantized, token by token against one step: same first choice | 151 of 160 | 156 of 160 |
| 1,294 tokens in `plain`: mean KL to the reference | 0.50 | 0.42 |
| 1,294 tokens in `plain`: same first choice | 1,125 | 1,136 |
| The 5 prompts against Ollama, 32 tokens | 1 is the same | 1 is the same |

The long text gave 0.46, 0.38, 0.42, and 0.50 in the 4 steps, and the reference with a slightly disturbed embedding is at 0.45. So these numbers do not tell the steps apart.

A token now takes 32 ms: 2 ms to build the graph and 30 ms to evaluate it. The large products took about 11 ms in the measurement of the first version, without the last projection of attention.

## Step 5: the layout and the type of the large matrices

`check/gpu_time.m` records how long the GPU works on every batch and every function. For a token of step 4, which took 32.9 ms, it said:

- The GPU was busy for 29.8 ms, so it did not wait for the CPU. Larger batches (`MLX_MAX_OPS_PER_BUFFER`, `MLX_MAX_MB_PER_BUFFER`) made it slower.
- The matrix that step 3 had put together took 8.6 ms, the most of all. It was stored by columns, for which MLX has a slower function.
- The output head took 2.4 ms, and the search for the largest size of a row 1.8 ms.

So the large matrices of attention and the head are now bfloat16, as in the file, and by rows. MLX adds up in f32 and rounds the result, which the model does at these places anyway. The logits need f32, so the head has a Metal function of its own. The search for the largest size uses more threads.

| | Step 5 | Step 4 |
| --- | --- | --- |
| Tokens per second, in turns | 42.0 to 44.0 | 29.9 to 30.2 |
| GPU busy per token | 19.4 ms | 29.8 ms |
| Peak memory | 19.1 GB | 22.1 GB |
| Attention of every visit alone, without rounding, against the reference | Equal to 5 decimals in all 48 | The same |
| `plain` on the 5 sequences: mean KL to the reference, same first choice | 0.0011, 160 of 160 | 0.0011, 160 of 160 |
| Quantized: mean KL to the reference, same first choice | 0.0068, 155 of 160 | 0.0068, 155 of 160 |
| Quantized, token by token against one step: same first choice | 153 of 160 | 151 of 160 |
| 1,294 tokens in `plain`: mean KL to the reference, same first choice | 0.50, 1,126 | 0.50, 1,125 |
| The 5 prompts against Ollama, 32 tokens | 1 is the same | 1 is the same |

## Step 6: the controllers

The controllers of q, k, and v in a looped visit now run as one batch. A message and the norms that go into its controller are one Metal function, and the forget values and gains are one product.

The gain is small: 43.7 to 45.5 tokens per second against 40.7 to 44.5 for step 5, in 6 runs each in turn, without one run of 36.1 that fell into a load of the CPU by other programs. The GPU is busy for 19.0 ms instead of 19.4 ms. The time of a function on its own had promised more, but these functions already overlapped.

| Check | Step 6 | Step 5 |
| --- | --- | --- |
| `blood test`, 8 seeds, without rounding | Off by less than 1e-4 of the largest value | |
| `plain` on the 5 sequences: mean KL to the reference, same first choice | 0.0012, 160 of 160 | 0.0011, 160 of 160 |
| Quantized: mean KL to the reference, same first choice | 0.0075, 156 of 160 | 0.0068, 155 of 160 |
| Quantized, token by token against one step: same first choice | 152 of 160 | 153 of 160 |
| 1,294 tokens in `plain`: mean KL to the reference, same first choice | 0.50, 1,127 | 0.50, 1,126 |
| The 5 prompts against Ollama, 32 tokens | 2 are the same | 1 is the same |

## Step 7: reading a prompt

Until step 6 a prompt was read at about 300 tokens per second at every length. In a step of 256 tokens the GPU was busy for 824 ms, and about 720 ms of that were the packed products of the experts. Each of the 2,048 choices read its matrix on its own, 5.4 GB for one product of all choices. That is close to what the memory can deliver, so faster arithmetic would not have helped.

Now a step of 64 tokens or more sorts its choices by expert. MLX then reads a matrix once for up to 16 rows (`sorted_indices` of `mlx_gather_qmm`). Shorter steps have too few choices per expert for that way of MLX and run as before, so the speed after the prompt does not change. Since [F013](/features/f013-drafting), steps of up to 8 tokens share the reading with a function of ours.

| Prompt | Step 6 | Step 7 | Tokens per second in the prompt |
| --- | --- | --- | --- |
| 300 tokens | 1.0 s | 0.32 s | 930 |
| 1,294 tokens | 4.3 s | 1.3 s | 1,010 |
| 5,000 tokens, a repeated text | 16.5 s | 5.0 s | 1,000 |

A step also has up to 512 tokens instead of 256. For the prompt of 5,000 tokens:

| Tokens per step | Time | Peak memory |
| --- | --- | --- |
| 256 | 5.8 s | 22.0 GB |
| 512 | 5.1 s | 22.9 GB |
| 1,024 | 4.6 s | 24.8 GB |
| 2,048 | 4.5 s | 27.9 GB |

Most checks below run short steps for part of the text or all of it. The rows with 300 and 1,294 tokens are those that test the new order.

| Check | Step 7 | Step 6 |
| --- | --- | --- |
| `blood test`, 8 seeds: products in the new order against the old one | Off by less than 2e-6 of the largest value | |
| Experts of every visit alone, 300 tokens, without rounding: the worst of 14,400 rows, against the old order | Off by 9e-7 | |
| The same, quantized | Off by 0.0019, and 9 rows by more than 0.001 | |
| `plain` on the 5 sequences: mean KL to the reference, same first choice | 0.0012, 160 of 160 | 0.0012, 160 of 160 |
| Quantized: mean KL to the reference, same first choice | 0.0075, 156 of 160 | 0.0075, 156 of 160 |
| Quantized, token by token against one step: same first choice | 152 of 160 | 152 of 160 |
| 1,294 tokens in `plain`: mean KL to the reference, same first choice | 0.41, 1,116 | 0.50, 1,127 |
| 1,294 tokens quantized, new order against old: mean KL, same first choice | 0.0021, 1,278 | |
| The 5 prompts against Ollama, 32 tokens | 2 are the same | 2 are the same |

On the long text the reference with a slightly disturbed embedding is at 0.45 and 1,128. The new order adds the same numbers in another sequence, and the last bits differ. Close choices of an expert or a scale can then fall the other way.

`visits` without `precise` had failed since step 5, because it read the bfloat16 output of attention as f32. It works again.

## Step 8: attention over long texts

After a prompt of 5,000 tokens a token took the GPU 28.4 ms, against 19.0 ms after a short one. All of the difference was attention: 5.0 ms for the products of queries and keys, 2.2 ms for the softmax, 1.0 ms for the sums of the values, and the copies of all keys and values, which every token made.

- A step of at most 8 tokens now does scores, softmax, and sums in one Metal function, in blocks of 32 keys. A second function puts the blocks together and applies the sink and the gate. Longer steps, which read a prompt, run as before. The limit of 8 was not tuned.
- Keys and values are stored in bfloat16 instead of f32. They were rounded to it before, so nothing is lost.
- They are in buffers with room for 1,024 more tokens, and MLX writes the new rows into them. That works only if nobody else holds the old array, so a step frees its old caches before the evaluation. A sliding window moves its last 1,023 rows to a new buffer when the room is used up.

Blocks of 64 keys were slower after a short prompt, by about 0.4 ms of GPU time per token.

| Prompt | Step 8, tokens per second after it | Step 7 | Peak memory, step 8 | Step 7 |
| --- | --- | --- | --- | --- |
| 19 tokens | 45.3 to 45.4 | 45.1 to 45.4 | 19.2 GB | 19.0 GB |
| 300 tokens | 44.8 to 44.9 | 42.1 to 42.3 | 20.7 GB | 20.5 GB |
| 1,294 tokens | 42.7 | 35.4 to 35.9 | 21.2 GB | 21.9 GB |
| 5,000 tokens, a repeated text | 41.3 to 41.5 | 31.6 to 31.7 | 21.7 GB | 22.9 GB |

These are 59 tokens, in turns, 3 runs for the first row and 2 for the others. One run of step 7 with 40.0 in the first row is left out, because other programs used the machine.

| Check | Step 8 | Step 7 |
| --- | --- | --- |
| `blood test`, without rounding, 8 seeds, also past the end of the window and of the first buffers | Off by less than 1e-5 of the largest value | |
| Attention of every visit alone, 300 tokens in one step, without rounding, against the reference | Equal to 5 decimals in all 48 | The same |
| `plain` on the 5 sequences: mean KL to the reference, same first choice | 0.0012, 160 of 160 | 0.0012, 160 of 160 |
| Quantized: mean KL to the reference, same first choice | 0.0075, 156 of 160 | 0.0075, 156 of 160 |
| Quantized, token by token against one step: mean KL, same first choice | 0.0133, 152 of 160 | 0.0118, 152 of 160 |
| 1,294 tokens in `plain`: mean KL to the reference, same first choice | 0.41, 1,116 | 0.41, 1,116 |
| The last 244 of them token by token: mean KL to the reference, same first choice | 0.091, 228 | 0.090, 230 |
| The same, against larger steps | 0.031, 240 | 0.045, 241 |
| The 5 prompts against Ollama, 32 tokens | 2 are the same | 2 are the same |

The rows that go token by token are those that test the new functions with the real weights. The others show that longer steps did not change.

## Left for later

`./mlx-blood check` of [F003](/features/f003-fast-checks) passes for step 8. These items are small:

1. The rest of a prompt. The last step can have fewer than 64 tokens, and then each of them takes about 3.3 ms, as before step 7.
2. Conversions between f32 and bfloat16, below 1 ms.
3. The large products are now most of a token: about 4 ms for the experts, 5 ms for the matrices of attention, and 1.3 ms for the output head.

## Also open

- Some runs are much slower, down to 1.5 tokens per second. It happened while other programs used the CPU, which fits, but was not proven. One run of step 6 made 13 tokens per second while a build and the Spotlight index had the load at 78. A minute later it made 45.
- Does Ollama quantize the inputs of the experts, and how much does its drafter add? Its model contains the drafter DFlash2 (seen on 2026-12-31), which would explain why its speed varies from 42 to 69. So its number is not a clean comparison. See [F013](/features/f013-drafting).
