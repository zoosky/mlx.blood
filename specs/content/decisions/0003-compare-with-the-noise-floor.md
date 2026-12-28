---
title: "Compare with the noise floor"
uid: 01a2bea9-3358-71b1-bccb-ecc3ac61af77
alias: "0003"
state: "proposed"
date: 2026-12-28
lead: "A result is right when it differs from the reference no more than the reference differs from itself."
epic: "e001"
file_refs: ["check/ref_noise.py", "check/bins.py"]
related: ["f001", "f003"]
---

## Context and Problem Statement

Equal tokens are the obvious test, but they are out of reach. With quantized inputs the program differs from itself in 6 of 160 first choices, depending only on whether tokens run one by one or together. When is a result good enough?

## Considered Options

* Compare with the noise floor of the reference
* Ask for the same tokens
* A fixed limit for the error of the logits

## Decision Outcome

Proposed option: "Compare with the noise floor". The reference runs twice, the second time with its embedding disturbed by up to 0.4%. The difference between the two runs is the limit.

### Consequences

* Good, because it separates mistakes from rounding. It cleared the forward pass on a text of 1,294 tokens, where the mean difference alone looked like a bug.
* Good, because it still finds mistakes in single visits when it is combined with the check of each visit alone, where nothing adds up.
* Bad, because the reference needs a second run.
* Bad, because the 0.4% was chosen by judgment. It is close to the precision of bfloat16.
