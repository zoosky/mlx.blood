---
title: "Drafting"
uid: 01a2cd6a-b059-7509-8ed2-4d1b2681260a
alias: "f013"
state: "proposed"
priority: "high"
complexity: "high"
epic: "e001"
date: 2026-12-31
lead: "Guess the next tokens and check them in one step, so that an answer needs fewer steps."
dependencies: ["f004", "f009"]
acceptance:
  - text: "With temperature 0, an answer has the same tokens with and without drafting, on the stored prompts."
    done: false
  - text: "With other temperatures, a test shows that the tokens follow the same probabilities as without drafting."
    done: false
  - text: "The 10 tasks of F012 write at least 1.4 times as many tokens per second as without drafting, and as many are solved."
    done: false
  - text: "Conversations, points, and answers in turn work with drafting, and all checks pass."
    done: false
file_refs: ["src/model.blood", "src/experts.blood", "server/engine.blood"]
related: ["e001", "f004", "f009", "f012"]
---

## Why

A token takes about 22 ms, and most of that is reading weights ([F004](/features/f004-speed)). A step of several tokens shares some of that work. MTPLX, another program for this model on a Mac, and Ollama both have a drafter. We do not.

## What a step costs today

The greedy answer of the model, read again in steps of different length. 96 tokens, 3 rounds, on the M3 Ultra, measured on 2026-12-31. The first number is after a short prompt, the second after 1,294 tokens.

| Tokens in the step | Time | Same choice as one by one |
| --- | --- | --- |
| 1 | 22.0 and 23.1 ms | |
| 2 | 26.3 and 27.4 ms | 96 and 91 of 96 |
| 3 | 30.5 and 31.7 ms | 96 and 94 of 96 |
| 4 | 34.9 and 36.1 ms | 96 and 91 of 96 |
| 6 | 43.0 and 44.4 ms | 95 and 92 of 96 |
| 8 | 51.5 and 53.3 ms | 95 and 92 of 96 |

- **Each further token costs about 4.3 ms, a fifth of the first one.** So drafting pays already, before anything is made faster.
- **The choices are not always the same.** A logit differed by up to 4.5. With temperature 0, drafting would change some answers. The cause is not known yet. MLX uses other functions for one row than for several, and a small difference can choose another expert.

## Where the guesses can come from

**The text so far.** If the last 3 tokens stood in the conversation before, guess the 3 that followed. The answers of the 10 sessions of F012, replayed with the times above:

| Guesses | Tokens per round | Guesses that were right | Expected speed |
| --- | --- | --- | --- |
| None | 1 | | 45 per second |
| 3 | 1.44 | 47% | 55 per second |
| 7 | 1.53 | 29% | 51 per second |

This is an estimate, because the text was not in the exact format of the model.

**A drafter.** There are two for this model. The tokens per round are from the page of DFlash2, for up to 7 guesses. The speed is an estimate with our step times and 5 ms for the drafter, which is a guess.

| Drafter | From | Size | Tokens per round, code (HumanEval) and chat (MT-Bench) | Expected speed |
| --- | --- | --- | --- | --- |
| DSpark | Thinking Machines, `mtp.safetensors` of the model | 636 MB | 3.66 and 2.95 | 60 to 70 per second |
| DFlash2 | Inco AI, `incoai/Inkling-2-Mini-DFlash2` | 990 MB | 4.80 and 3.90 | 70 to 85 per second |

**DFlash2 is the better choice** if these numbers hold. llama.blood has it too, under MIT, with its layout and kernels to follow. Its publisher measured both drafters, so the comparison is not independent.

## Plan

1. **Same results.** Find why a token gets other logits in a longer step, and make them equal for up to 8 tokens.
2. **Rounds with copied text.** Guess, check, keep what is right, and take back the rest from all caches. This needs no new model and tests everything that a drafter needs too.
3. **The drafter**, with the rule for temperatures above 0: a guess stays with the probability that keeps the model's own distribution.
4. **Cheaper steps**, if the times then show that it matters: read an expert once when several tokens of a step choose it.

Each step is measured before the next one begins.

## What we do not take from MTPLX

Its code. Its notice asks every product that includes it to show "Powered by MTPLX". The ideas are described there, and llama.blood and the publishers of the drafters are the sources for the formulas.
