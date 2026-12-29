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

## Next

GPU time of a token now, with every function in a batch of its own:

| Part | Time |
| --- | --- |
| Large products of attention | 5.1 ms |
| Packed products of the experts | about 4.3 ms |
| Controllers of the looped visits: 3 small products each, and the blend | about 4 ms |
| Output head | 1.3 ms |
| The rest, more than 2,000 short operations | about 8 ms |

1. The controllers. 96 of them run per token, 4 in each looped visit, one by one. The 3 of q, k, and v could run as one.
2. Conversions between f32 and bfloat16, about 1 ms, which go away when the Metal functions write bfloat16.
3. Keys and values are copied into a new array for every token and every visit. That grows with the length of the text, and these measurements have less than 80 tokens.

## Also open

- Some runs are much slower, down to 1.5 tokens per second. It happened while other programs used the CPU, which fits, but was not proven.
- Does Ollama use the drafter of the model, and does it quantize the inputs of the experts? Without both answers its number is not a clean comparison.
