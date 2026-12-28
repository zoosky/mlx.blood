---
title: "Contexts beyond 8,192 tokens"
uid: 01a2bea9-333a-7069-a981-d3de35e976c8
alias: "f005"
state: "proposed"
priority: "medium"
complexity: "medium"
epic: "e001"
date: 2026-12-28
lead: "Check the part of the attention that only long contexts reach, and measure memory."
dependencies: ["f001"]
acceptance:
  - text: "A prompt of more than 8,192 tokens agrees with a reference within the noise floor on both sides of that position."
    done: false
  - text: "Memory and speed are recorded at 8,000, 32,000, and 128,000 tokens, or the page says at which length it stops working."
    done: false
file_refs: ["src/model.blood"]
related: ["e001"]
---

## Overview

From position 8,192 on, FULL layers multiply their queries and position vectors by `1 + 0.1 * ln((position + 1) / 8192)`. No test has reached that. The longest prompt so far has 1,294 tokens. The model allows 163,840 positions.

## Design notes

- The reference needed 240 seconds for 1,294 tokens on the CPU, so a full comparison at this length needs another way. One is to run single visits on made-up inputs with shifted positions.
- FULL layers run in 8 of the 48 visits and keep all keys and values, 8 KB per token and visit in float32. SWA layers keep 1,023 tokens.
