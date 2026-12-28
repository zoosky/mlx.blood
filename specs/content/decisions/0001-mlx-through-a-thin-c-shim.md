---
title: "MLX through a thin C shim"
uid: 01a2bea9-3344-7405-865a-faed197504ba
alias: "0001"
state: "accepted"
date: 2026-12-28
lead: "The model is written in Blood. C only passes array operations on."
epic: "e001"
file_refs: ["src/mlx_shim.c", "src/array.blood", "src/package.blood"]
related: ["e001", "f001"]
---

## Context and Problem Statement

Inkling 2 Mini should run on a Mac in Blood. The kernels of llama.blood for it exist only for NVIDIA GPUs. How does the model reach the Apple GPU?

## Considered Options

* MLX through its C API
* Metal kernels written by hand, as a part of llama.blood

## Decision Outcome

Chosen option: "MLX through its C API", because the experiment showed that it works with a small amount of code and gives results within the noise of the reference.

The shim has general operations only. It knows nothing of the model. Arrays are plain `u64` handles in Blood.

### Consequences

* Good, because the whole model is about 460 lines of Blood.
* Good, because `package.blood` builds and links everything.
* Bad, because the program needs the MLX libraries, 240 MB, installed at a fixed path.
* Bad, because the control over the GPU is limited to what MLX offers. The first version is several times slower than Ollama.

### Rules that follow

* Errors are sticky: the first one is kept, later calls return 0, and `eval` or a read reports it. Formulas need no `?` at every step.
* The shim holds a reference to every array it returns. Code that builds a long graph must call `mlx_sweep` often, or MLX cannot reuse memory.

## More Information

The Metal port of llama.blood is a separate plan, epic E001 of the repository `blood-llm`.
