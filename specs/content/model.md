---
title: The model
template: docs
menu:
  visible: true
  order: 1
---

What `src/model.blood` computes. The source is the CUDA kernels of llama.blood (`src/kernels/cuda/inkling/`), and the structure was checked against the `transformers` implementation (`inkling2_loop`).

## Shape

| Property | Value |
| --- | --- |
| Layers | 24. Layers 6 to 17 run 3 times, so a token makes 48 visits |
| Width and heads | 2,304; 24 query heads; 8 key and value heads of 128, each shared by 3 query heads |
| Attention kinds | FULL in layers 5, 11, 17, and 23. All others see a sliding window (SWA) of 1,024 tokens |
| Experts | 128 per layer, 8 per token, 1,152 inner channels |
| Expert weights | NVFP4 in layers 0 to 19, MXFP8 in layers 20 to 23 |
| Vocabulary | 200,058 tokens. The tables in the file have 201,024 rows |

Visit `v` runs layer `v` below 6, layer `6 + (v - 6) % 12` from 6 to 41, and layer `v - 24` from 42. **Every visit has its own caches**, also when it repeats a layer.

## Blocks and the depth mix

There is no plain residual stream. Six layers form a block. The first layer of a block starts a new sum, and the others add to it. The input of every attention and of every expert step is a mix over the embedding, the finished blocks, and the running one: each is divided by its RMS, scored against a learned query, and weighted by a softmax. FULL layers have three queries, for q, k, and v.

## The loop

Each of the 3 passes starts again from the state before layer 6. In passes 2 and 3 a message comes from the last two blocks of the pass before, one each for q, k, v, and the experts. A controller of rank 64 decides how much of the input to forget and how much of the message to add.

## Attention

- Queries, keys, and the position vectors are scaled down to a largest length. Values are divided by their RMS.
- Keys and values go through a causal convolution over 4 tokens. In FULL layers its weights also depend on the token.
- The position bias covers 1,024 distances. In FULL layers keys further away have no bias; in SWA layers they are not seen.
- A sink takes part of the softmax and adds nothing to the output.
- The output of attention and that of the experts each go through one more causal convolution over 4 tokens.

## Experts

- The router adds a bias to choose 8 experts, but the bias does not enter their weights. The weights sum to 8.
- An expert is `W2 * act(W13 * x)`. The outputs of `W13` are gate and up channels **in turn**, not two halves.
- **The inputs of both products are quantized like the weights.** For NVFP4, each block of 16 tries two scales and keeps the one with the smaller sum of absolute errors. `plain` turns this off.

## Weight formats

| Format | Code | Scale |
| --- | --- | --- |
| NVFP4 | E2M1, 4 bits, the first of a byte in the low bits | E4M3 for every 16 inputs, times `amax / denominator` of the expert |
| MXFP8 | E4M3, 8 bits | A power of two for every 32 inputs, `2^(byte - 127)` |

MLX has both as its modes `nvfp4` and `mxfp8`. It has no scale per expert in `gather_qmm`, so the code applies `amax / denominator` to the product.

## Where results are rounded

The CUDA kernels round to bfloat16 after most products, and so does `rounded()` in the code. Without this the results are closer to float32, but not closer to what upstream computes.

## Pitfalls

- The order of additions and multiplications in the quantizer decides near ties. Follow `ink.cuh` of llama.blood.
- Tap order: the static taps of SWA layers and of the two outer convolutions have the oldest token first. All taps in FULL layers, static and dynamic, have the newest first.
- The model is very sensitive. A change of 0.4% in the embedding moves some logits a lot, see [F001](/features/f001-forward-pass). Compare with the noise floor, not with zero.
- The files of a Hugging Face cache are symbolic links. Take the size from the open file.
