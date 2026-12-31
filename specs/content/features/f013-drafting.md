---
title: "Drafting"
uid: 01a2cd6a-b059-7509-8ed2-4d1b2681260a
alias: "f013"
state: "in_progress"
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
file_refs: ["src/array.blood", "src/attn.blood", "src/model.blood", "src/experts.blood", "server/engine.blood"]
related: ["e001", "f004", "f009", "f012"]
---

## Why

A token takes about 22 ms, and most of that is reading weights ([F004](/features/f004-speed)). A step of several tokens shares some of that work. MTPLX, another program for this model on a Mac, and Ollama both have a drafter. We do not.

## What a step cost before this feature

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
- **The choices are not always the same.** A logit differed by up to 4.5. With temperature 0, drafting would change some answers. Step 1 below repairs this.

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

1. **Same results.** Done, see below. Find why a token gets other logits in a longer step, and make them equal for up to 8 tokens.
2. **Rounds with copied text.** Guess, check, keep what is right, and take back the rest from all caches. This needs no new model and tests everything that a drafter needs too.
3. **The drafter**, with the rule for temperatures above 0: a guess stays with the probability that keeps the model's own distribution.
4. **Cheaper steps**, if the times then show that it matters: read an expert once when several tokens of a step choose it.

Each step is measured before the next one begins.

## Step 1: the same results in short steps

A token now has the same logits in steps of 1 to 8 tokens, to the last bit.

The arrays of 4 single steps and of one step of 4 were compared one after another. The first difference was in attention in layer 1, 2, or 3, and as small as 5e-6. A later choice of an expert then fell the other way, and the difference grew. There were two causes:

- **The products.** MLX multiplies one row with another function than several, and the last bits of the sums differ. Steps of up to 8 tokens now use a function of ours, `few_product`, which adds up every row in the same order. It reads the weights once for all rows. Alone, it takes 0.69 ms for 8 rows, where MLX takes 1.01, and for one row both take about 0.64.
- **The blocks of keys.** In a window, attention began its blocks of 32 keys at the first key of the step. So a token had other blocks in a longer step. Now they begin at multiples of 32 of the position.

| Tokens in the step, after 1,294 tokens | Before | After | Same choice before | After |
| --- | --- | --- | --- | --- |
| 1 | 22.8 to 23.0 ms | 22.9 to 23.3 ms | | |
| 2 | 27.1 to 27.4 ms | 27.5 to 27.9 ms | 60 of 64 | 64 of 64 |
| 4 | 35.7 to 36.0 ms | 36.2 to 37.2 ms | 60 of 64 | 64 of 64 |
| 6 | 44.0 to 44.2 ms | 45.5 to 46.4 ms | 56 of 60 | 60 of 60 |
| 8 | 52.9 to 53.1 ms | 54.8 to 55.9 ms | 61 of 64 | 64 of 64 |

These are the fastest steps of 4 rounds, in turns with the program before, because a build was running. Longer steps are up to 5% slower. The reason was not looked for.

`./mlx-blood check` now reads 72 tokens one by one and in two other ways, past the window and past the first buffers, and wants the same bytes. The other checks against the old program:

| Check | Before | After |
| --- | --- | --- |
| Short texts, token by token: difference from the reference | 0.0061 | 0.0052 |
| End of the long text, token by token | 0.0140 | 0.0110 |
| Server, best of 6 answers during a build | 44.2 tokens per second | 43.8 |
| A file with a control token in its text, 48 random answers: the model calls the tool | 45 | 40 |

The last row can be chance (p is about 0.2). Every call was right in both. In the other answers the model refused, wrote the call as text, or only said that it had written the file. Two tests of `check/server.py` depended on the exact words of the model, and no longer do.

Steps of more than 8 tokens, which read a prompt, are as before and still differ from single tokens in the last bits. Drafting does not mix the two.

## What we do not take from MTPLX

Its code. Its notice asks every product that includes it to show "Powered by MTPLX". The ideas are described there, and llama.blood and the publishers of the drafters are the sources for the formulas.
