---
title: "Forward pass"
uid: 01a2bea9-3314-74dd-a3d9-b3d4d28dcd66
alias: "f001"
state: "done"
priority: "critical"
complexity: "high"
epic: "e001"
date: 2026-12-28
lead: "The whole model on the GPU, compared with a reference."
dependencies: []
acceptance:
  - text: "A Blood binary multiplies matrices on the GPU through mlx-c, and the result equals the CPU."
    done: true
  - text: "Expert matrices in both formats decode to the values of an independent CPU decoder."
    done: true
  - text: "Every visit alone is within a relative error of 0.005 of the reference, in the same arithmetic."
    done: true
  - text: "The logits differ from the reference no more than the reference differs from itself when its input is disturbed slightly."
    done: true
  - text: "Greedy decoding of 5 prompts, 32 tokens each, gives the same tokens as Ollama."
    done: false
file_refs: ["src/mlx_shim.c", "src/array.blood", "src/weights.blood", "src/model.blood", "src/decode.blood", "check/README.md"]
related: ["e001", "0001", "0002", "0003"]
---

## Overview

This began as an experiment with four gates in the repository `blood-llm` (its page F007). The results are copied here, because later work compares with them. "Probe" is the name that the program had then.

The last acceptance item is open on purpose: 3 of 5 prompts are identical, and the noise of the model explains the others.

All runs: 2026-12-28, Apple M3 Ultra with 96 GB, Blood 0.0.26, mlx-c 0.8.0, MLX 0.33.0, `transformers` 5.27.1 with torch 2.16.0. `M` is the snapshot directory of the model. `check/README.md` has every command in order. The comparison scripts were not run again after the code moved here; `bridge` and one prompt were, with the same tokens.

These are the results of the first version. [F004](/features/f004-speed) changed the quantization of the expert inputs. Since then 1 of the 5 prompts is identical, and the logits are closer to the reference.

## Results

### Gate 1, pass

`./mlx-blood bridge`

- 0 of 4,096 values differ from the CPU, on `Device(gpu, 0)`. An MLX error comes back to Blood as a normal failure.
- `package.blood` is enough to link it. `include_dirs` and `-isystem` refuse a directory outside the package, but `-I/opt/homebrew/include` in `c_flags` is accepted.
- The binary has 458 KB, but it needs the installed MLX libraries, which are 240 MB. A run of this command takes about 0.05 seconds.

### Gate 2, pass

`./mlx-blood decode M`

- 16 matrices (layers 0, 13, 20, and 23, both matrices, experts 0 and 77) decode to exactly the values of the CPU decoder: 0 of 63.7 million differ.
- MLX has both formats built in, as the modes `nvfp4` and `mxfp8`, and multiplies with the packed weights. Nothing is expanded, and the whole model takes 21.2 GB.
- NVFP4 has one more factor per expert (`amax / denominator`), which the probe applies to the product.

### Gate 3

`check/ref32.py M IDS REF`, `./mlx-blood visits M REF 300 plain [precise]`, `check/visits.py REF`

Each of the 48 visits runs alone on the inputs that the reference had for a text of 300 tokens. The numbers are relative errors against the reference in float32.

| Part | Probe, rounding as on CUDA | Probe, no rounding | Reference in bfloat16 |
| --- | --- | --- | --- |
| Attention, median and largest | 0.0050, 0.0068 | 0.0000, 0.0000 | 0.0107, 0.0188 |
| Experts, median and largest | 0.0047, 0.0055 | 0.0034, 0.0044 | 0.0033, 0.0036 |
| Visits within 0.005 (attention, experts) | 24, 33 of 48 | 48, 48 of 48 | 0, 48 of 48 |

So the operations are right. What remains in the experts is consistent with the reference rounding its expanded expert weights to bfloat16, which the probe does not do.

The quantization of the expert inputs is not part of the reference, so it was compared with the PyTorch code of `fouroversix` 1.0.5, the library whose rule the model file names (`check/quant.py`). On the same inputs:

- NVFP4: 855 of 1,900,800 blocks differ. With its multiplications in the order that the probe used, 219 differ, and in all of them both choices have the same error. That order was not quite the one of the CUDA kernels. F004 corrected it.
- MXFP8: 0 of 2,764,800 values differ from a separate implementation of the format. `fouroversix` has no code for this one.

The whole model, with the logits of all positions compared:

| Text | Compared with the reference | KL median | KL mean | Same first choice |
| --- | --- | --- | --- | --- |
| 300 tokens | Reference with its embedding disturbed by up to 0.4% | 0.0037 | 0.21 | 273 of 300 |
| 300 tokens | Probe | 0.0041 | 0.15 | 271 of 300 |
| 1,294 tokens | Reference, disturbed in the same way | 0.0052 | 0.45 | 1,128 of 1,294 |
| 1,294 tokens | Probe | 0.0052 | 0.47 | 1,119 of 1,294 |

The mean on the long text is large because single tokens differ a lot, by a KL of up to 17. The disturbed reference does the same, to the same degree and mostly at the same places, so the model itself is that sensitive there. The probe is as close to the reference as the reference is to itself. The agreement does not get worse beyond the attention window of 1,024 tokens, nor when the last 44 tokens run one by one over the caches.

### Gate 4

`check/prompts.py M WORK LLAMA_BLOOD`, `./mlx-blood generate M IDS 32 [plain]`, `check/tokens.py M WORK`, `check/ref_forced.py`, `check/forced.py`

- Free running, 3 of 5 prompts give the same 32 tokens as Ollama. Prompt 3 parts at token 9 and prompt 4 at token 8, where Ollama's first choice leads by 0.57 and 0.14 in log probability. In `plain` mode 2 of 5 are the same, and the other three part at leads below 0.09.
- With Ollama's tokens given, 155 in all, the first choice is Ollama's this often:

| Implementation | Same as Ollama | Median difference of the lead |
| --- | --- | --- |
| Reference | 152 | 0.31 |
| Reference, disturbed | 151 | 0.29 |
| Probe, `plain` | 152, with the same 3 misses as the reference | 0.29 |
| Probe, quantized inputs | 152, with other misses | 0.41 |

The probe and the reference were also compared directly on these sequences, 160 positions:

| Compared | KL mean | Same first choice |
| --- | --- | --- |
| Reference, disturbed, with itself | 0.0012 | 159 |
| Probe, `plain`, with the reference | 0.0010 | 160 |
| Probe, `plain`: token by token with one step | 0.0011 | 159 |
| Probe, quantized inputs: token by token with one step | 0.0111 | 154 |

Quantized inputs make the model about ten times as sensitive to rounding, because a tiny difference can flip a 4-bit code. The probe then differs from itself in 6 of 160 first choices, so 32 equal tokens on every prompt cannot be expected from two implementations. That is what upstream found too.

The stop condition is not met, because this noise explains the differences. The experiment asked for the same tokens on all 5 prompts. That was not met.

### Observations

- 9 to 11 tokens per second after a short prompt, against 42 to 69 in Ollama on the same machine. After 1,294 tokens it is 10.5 per second, and that prompt takes 5.6 seconds. Runs vary: single ones were as slow as 1.5 to 6 per second while the program was being changed, and the cause was not isolated. Load takes 5 to 6.5 seconds, and the peak is 22.1 GB with a short prompt and 23.7 GB with 1,294 tokens.
- The C shim must let go of intermediate arrays while a step is built. Holding them until its end stopped MLX from reusing memory, and a prompt of 1,294 tokens did not finish.

### Not verified

- The whole model with quantized inputs, which is how it was made to run. Each part is checked, but no complete reference with them runs on this machine: `transformers` refuses to load the format, and its quantizer needs an NVIDIA GPU.
- Positions from 8,192 on, where the scale of the FULL layers begins to change.
