---
title: "Inkling 2 Mini on MLX"
uid: 01a2bea9-330b-7758-bc05-85fa3a6fe768
alias: "e001"
state: "in_progress"
date: 2026-12-28
lead: "From a verified forward pass that takes token IDs to a program you can talk to."
related: ["f001", "f002", "f003", "f004", "f005", "f006", "f007", "f008", "f009", "f010", "f011", "f012", "f013", "f014", "0004"]
---

## Problem

Inkling 2 Mini runs in llama.blood only on NVIDIA GPUs. mlx.blood runs it on a Mac at about 45 tokens per second, and with a drafter at 64 to 91.

## Target

`mlx-blood` takes text and answers with text, at a speed that is pleasant to use, and its output stays within the noise of the reference. `mlx-blood-server` gives other programs the same model.

## Features

| Feature | Role |
| --- | --- |
| F001 | The forward pass. Done, and the base for the rest |
| F002 | Text in and out, so that the program can be used at all. Done |
| F003 | Checks that run without the 50 GB reference, so that later changes are safe. Done |
| F004 | Speed. Done |
| F005 | Contexts beyond 8,192 tokens. Done |
| F006 | Conversations, with the model loaded once. Done |
| F007 | Sampling. Done |
| F008 | A line editor for the questions. Done |
| F009 | A server for other programs, with tool calls. Done |
| F010 | A real coding agent, OpenCode, on the server. Done |
| F011 | Faster first answers for agents. Done |
| F012 | How reliable the coding agent is. Done |
| F013 | Drafting, for fewer steps per answer. Done |
| F014 | Conversations on disk, for a restart in a long session. All 4 steps are done. Open is whether an answer after a restart must be the same when a program sends everything back |

F003 comes before F004, because work on speed changes the code that the checks protect.

## Not planned yet

Several answers at once, the interface of Anthropic, and vision.

## Risks

- **MLX is a 240 MB dependency** with a C API that can change between versions. Homebrew updates it without asking.
- **No complete reference.** No implementation that runs on a Mac is known to quantize the expert inputs and to show its logits for comparison.
