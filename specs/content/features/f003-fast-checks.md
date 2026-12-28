---
title: "Checks without the large reference"
uid: 01a2bea9-3327-7224-a920-b1efb1aa2a8e
alias: "f003"
state: "proposed"
priority: "high"
complexity: "medium"
epic: "e001"
date: 2026-12-28
lead: "A regression check that takes a minute and needs no Python."
dependencies: ["f001"]
acceptance:
  - text: "`blood test` covers the operations of the shim, the decoders, and the quantizer of the expert inputs, without the model file."
    done: false
  - text: "One command compares the logits of a fixed prompt with a stored result and fails when the difference is above the noise floor."
    done: false
  - text: "The check of the whole model takes about a minute."
    done: false
file_refs: ["check/README.md", "src/decode.blood", "src/model.blood"]
related: ["e001", "0003"]
---

## Overview

The checks in `check/` need Python, torch, `transformers`, about 50 GB of memory, and several minutes. Nobody runs that after every change. `blood test` covers only the quantizer of the expert inputs so far.

## Design notes

- The logits of 19 tokens are 15 MB. Storing the first few choices of each position with their values is enough.
- Use a long prompt as well. A prompt of 19 tokens showed nothing when a step of 1,294 tokens failed for lack of memory.
- The limit has to come from the noise floor, see [decision 0003](/decisions/0003-compare-with-the-noise-floor).
