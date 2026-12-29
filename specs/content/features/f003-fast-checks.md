---
title: "Checks without the large reference"
uid: 01a2bea9-3327-7224-a920-b1efb1aa2a8e
alias: "f003"
state: "done"
priority: "high"
complexity: "medium"
epic: "e001"
date: 2026-12-28
lead: "A regression check that takes a minute and needs no Python."
dependencies: ["f001"]
acceptance:
  - text: "`blood test` covers the operations of the shim, the decoders, and the quantizer of the expert inputs, without the model file."
    done: true
  - text: "One command compares the logits of a fixed prompt with a stored result and fails when the difference is above the noise floor."
    done: true
  - text: "The check of the whole model takes about a minute."
    done: true
file_refs: ["src/check.blood", "src/array_tests.blood", "src/decode.blood", "check/pack.py", "check/reference.bin", "check/README.md"]
related: ["e001", "0003"]
---

## Overview

The checks in `check/` need Python, torch, `transformers`, about 50 GB of memory, and several minutes, so nobody ran them after every change. Two commands now do most of that work:

```sh
blood test                 # the unit tests, in a few seconds, without the model
./mlx-blood check $M       # the whole model in 22 seconds
```

`check` runs the tokenizer on stored texts, the bridge, the decoders, and 6 comparisons with stored results of the reference. It ends with exit code 1 when one is above its limit.

## The stored reference

`check/reference.bin` (190 KB, made by `check/pack.py`) has the 16 most likely tokens of `transformers` for 160 positions of the 5 short texts and 1,294 of the long one. They are results of the reference and not of `mlx-blood`, so that a mistake of today does not become the standard.

The difference at a position is the KL divergence, with all other tokens as one more. It counts for at most 0.1. Without that, a few positions decide the mean of the long text: it went from 0.38 to 0.50 between builds that were equally good, and with it from 0.0271 to 0.0286.

## Limits

| Comparison | Now | Good runs, at most | Reference disturbed | Limit |
| --- | --- | --- | --- | --- |
| Short texts, plain | 0.0012 | 0.0015 | 0.0012 | 0.0018 |
| Short texts | 0.0064 | 0.0067 | none | 0.010 |
| Short texts, token by token | 0.0061 | 0.0061 | none | 0.010 |
| Long text, plain | 0.0283 | 0.0286 | 0.0268 | 0.030 |
| Its last 244 tokens, token by token | 0.0140 | 0.0140 | 0.0109 | 0.018 |
| Long text | 0.0346 | 0.0346 | none | 0.038 |

The limits are a little above the noise floor, because good builds are too. The rows without `plain` have no floor, since the reference does not quantize the inputs of the experts. For the long text without `plain` there are only 2 good runs, so that limit is the least certain. A change that goes slightly above a limit is a reason to look, for instance with the comparison of single visits in `check/README.md`, and not yet proof of a mistake.

## Does it find mistakes?

11 copies of the code got a mistake each. The limits were set after the first 8, and the last 3 came later.

| Mistake | `blood test` | `check` |
| --- | --- | --- |
| Single tokens see 512 keys instead of 1,024 | Found | Found |
| No attention sink for single tokens | Found | Found |
| Relative positions off by one for single tokens | Found | Found |
| The weights of two experts swapped | Found | Found |
| The largest number of a row misses the first 8 columns | Found, after the test got better data | **Not found** |
| The messages of keys and values swapped | **Not found** | Found |
| The convolution remembers the wrong rows | Found | Found |
| No router bias in one of 24 layers | **Not found** | Found, narrowly |
| The fixed taps of FULL layers in the wrong order | **Not found** | Found |
| 24 instead of 25 in the activation | Found | Found |
| No quantization of the inputs of the experts | **Not found** | Found, by a rule of its own |

So neither command replaces the other. The tests know the functions, and the check knows how the model puts them together.

## Not covered

- Positions from 8,192 on in the whole model. `blood test` covers the growth of the queries there.
- The quantization of the expert inputs in the whole model against another implementation, because none is known that runs on a Mac.
- Speed. `generate` prints it.

An error of MLX now goes away once it has been reported. Before, every later operation failed as well, which these tests brought to light.
