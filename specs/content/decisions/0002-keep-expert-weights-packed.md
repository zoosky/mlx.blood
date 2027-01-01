---
title: "Keep the expert weights packed"
uid: 01a2bea9-334e-77c8-904d-4575b2c09724
alias: "0002"
state: "accepted"
date: 2026-12-28
lead: "MLX multiplies with the 4-bit and 8-bit weights as they are in the file."
epic: "e001"
file_refs: ["src/model.blood", "src/mlx_shim.c"]
related: ["e001", "f001"]
---

## Context and Problem Statement

The expert weights are NVFP4 and MXFP8. Expanded to 16 bits they take about 49 GB instead of 19 GB. Should they be expanded when the model is loaded?

## Considered Options

* Keep them packed and use the quantized products of MLX
* Expand them to bfloat16 at load
* Expand the 8 experts of a token when they are needed

## Decision Outcome

Chosen option: "Keep them packed", because MLX has both formats built in (`nvfp4` and `mxfp8`), and its decoded values equal those of our own decoder in all 63.7 million values compared.

### Consequences

* Good, because the model takes 21.2 GB and loads in 5 to 6 seconds.
* Good, because the weights are not rounded a second time, as they are when expanded to bfloat16.
* Bad, because MLX does not know the scale per expert of NVFP4. The code multiplies the product with it.
* Since F013, steps of up to 8 tokens use a product of ours on the same packed weights, because MLX reads an expert again for each token there.
