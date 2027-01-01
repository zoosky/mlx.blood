---
title: "Drafting"
uid: 01a2cd6a-b059-7509-8ed2-4d1b2681260a
alias: "f013"
state: "done"
priority: "high"
complexity: "high"
epic: "e001"
date: 2026-12-31
lead: "Guess the next tokens and check them in one step, so that an answer needs fewer steps."
dependencies: ["f004", "f009"]
acceptance:
  - text: "With temperature 0, an answer has the same tokens with and without drafting, on the stored prompts."
    done: true
  - text: "With other temperatures, a test shows that the tokens follow the same probabilities as without drafting."
    done: true
  - text: "The 10 tasks of F012 write at least 1.4 times as many tokens per second as without drafting, and as many are solved."
    done: true
  - text: "Conversations, points, and answers in turn work with drafting, and all checks pass."
    done: true
file_refs: ["src/array.blood", "src/attn.blood", "src/model.blood", "src/experts.blood", "src/guesser.blood", "src/draft.blood", "src/sampler.blood", "src/session.blood", "src/chat.blood", "server/engine.blood"]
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
2. **Rounds with copied text.** Done, see below. Guess, check, keep what is right, and take back the rest from all caches. This needs no new model and tests everything that a drafter needs too.
3. **The drafter**, also for temperatures above 0. Done, see below.
4. **Cheaper steps**, if the times then show that it matters: read an expert once when several tokens of a step choose it. Done, see below.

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

## Step 2: guesses from the text so far

`chat` and the server now guess tokens by copying. `--draft none` turns it off, and `--draft copy` is the default.

- **Where a guess comes from.** `Guesser` keeps the last place of every pair of tokens in the conversation. If the last 2 tokens stood there before, it guesses what followed: 1 token, 3 if at least 4 tokens are the same, and 7 if at least 10 are. In a replay of the sessions of F012 with the step times above, this rule was the best of 9, each tried with 2, 3, and 4 equal tokens: 57.8 tokens per second expected. That is an estimate, and the rule was chosen on the same sessions.
- **How it is checked.** `attempt` runs the last token and the guesses in one step. Then it draws the token after each of them in order, with the same random numbers as without guesses, and stops at the first that is not as guessed. So an answer does not depend on the guesses, at any temperature.
- **Taking back.** The keys and values of wrong guesses are written over by the next step. The 4 convolutions of a layer keep all inputs of the step until it is known how many tokens were right.
- **Special tokens** can only be the last guess, and the end of an answer is never guessed.

`./mlx-blood check` makes 60 tokens with 0 to 7 guesses in a step, right and wrong ones, past the window and past the first buffers, with temperature 0 and 1. The tokens and the last logits must be the same as without guesses.

17 recorded requests of F012 and 2 questions for prose, each with the same seed with and without guesses, at most 300 tokens: **all 19 answers were the same.**

| Answers | Tokens | Steps | Tokens per step |
| --- | --- | --- | --- |
| Of the agent | 2,799 | 2,032 | 1.38 |
| Prose | 598 | 571 | 1.05 |

The speed on a quiet Mac, measured on 2027-01-01 with the program after step 4, 15 requests in 2 runs each:

| Answers | With copied guesses | Without | Tokens per step |
| --- | --- | --- | --- |
| 13 of the agent | 49.5 and 49.5 per second | 41.1 and 41.2 | 1.30 |
| 2 for prose | 45.6 and 45.6 | 44.5 and 44.7 | 1.04 |

So copying makes the agent 1.2 times as fast, and prose 1.02 times. No answer became slower. The first times of this step were taken during a build and differed by up to a factor of 2, so they are not kept here.

Copying alone does not reach the 1.4 times of the acceptance criteria. That is for the drafter.

## Step 3: the drafter DFlash2

```sh
./mlx-blood chat $M --draft DIR           # the folder of incoai/Inkling-2-Mini-DFlash2, 990 MB
./mlx-blood-server $M --draft DIR
```

`src/draft.blood` has the drafter, with the formulas of llama.blood. It reads the states of the model after visits 4, 22, and 40 and the last one, and guesses 7 tokens in one pass.

- **At most 7 guesses, or fewer.** The drafter tells how sure it is of each. `worth` takes the number that gives the most tokens for the time. On 6 agent requests and 4 plain questions it was about as good as the best of 16 other rules.
- **Copying comes first** if the last 10 tokens stood in the text before. Otherwise the drafter guesses.
- **The same noise.** The model now draws with noise that depends only on the seed, the number of the draw, and the token ([F007](/features/f007-sampling)). The drafter knows it and guesses the draw itself. With temperature 1, that raised the tokens per round from 2.56 to 2.88 for plain questions and from 4.10 to 4.66 for agent requests, if all 7 guesses are checked. The model still draws exactly by its probabilities.
- **Conversations.** The drafter needs the last 2,040 tokens. Its context has room for 4,096, so going back to a point needs no copy, and it goes along when a beginning is copied. It takes 84 MB for each conversation.

**The product with the vocabulary** read its 922 MB again for every token of a step. Now up to 8 tokens share one reading: 1.45 ms for 7 rows, where it took 2.85 ms with a first shared version. This makes every step with guesses faster, also those with copied ones. The drafter takes 5.3 ms at best: 2.9 for its layers, 1.45 for the vocabulary, and 0.9 for the choice of the tokens.

15 requests on the server, one after another, each with the same seed, and at most 300 tokens. **All 15 answers were the same.**

| Answers | Without guesses | With the drafter | Tokens per step |
| --- | --- | --- | --- |
| 13 of the agent, 2,252 tokens | 39.0 per second | 85.1 | 3.67 |
| 2 for prose, 598 tokens | 43.3 | 58.6 | 2.03 |

The two ways ran one after the other, while builds used the Mac now and then. The times on a quiet Mac are in step 4.

**Checks:** `./mlx-blood check $M check DIR` runs everything with the drafter. It also wants the same answer with and without it, after going back, and in a copy, enough right guesses, and no memory left behind. The last one found a real fault: a handle was kept twice, so that every round left 84 MB behind, and the peak was 89 GB. It is 23.3 GB now, against 21.9 without the drafter. All parts of `check/server.py` and `check/terminal.py` pass with copying and with the drafter. The model check compares the drafter only from token 1,294 to 1,413, so not past its 2,040 tokens. The 13 agent requests in the table above are all longer than that, and their answers were compared.

**One request took more than 120 seconds** in a run where two test servers and Ollama worked at the same time. It did not happen again, neither with two servers for 200 seconds nor in the same tests alone. The likely reason is memory: the three together need about 78 GB, more than macOS gives the GPU of a Mac with 96 GB. That was not proven for this request. But later, with two model checks and the unit tests next to Ollama, MLX did report that the GPU was out of memory, and a check and a unit test failed. Each passes alone.

**The 10 tasks of F012**, once without guesses and once with the drafter, on 2027-01-01. Each way did 5 tasks first and 5 second.

| | Without guesses | With the drafter |
| --- | --- | --- |
| Solved | 8 | 10 |
| Out of time (180 s) | 2 | 0 |
| Time for all tasks | 864 s | 466 s |
| Tokens per second while answering | 18.7 | 43.8 |
| Tokens per step | 1.00 | 3.90 |

- **2.3 times as many tokens per second.** The goal was 1.4.
- **Both are about half as fast as usual**, because Ollama answered other requests on the same GPU the whole time. OpenCode also asks for a title while the first answer is written. So only the comparison counts, not the speeds.
- **The drafter does not make the agent better.** The 2 tasks that failed ran out of time. Without guesses but with a free GPU, all 10 were solved in F012. One run of each way cannot show a small difference.

**Open:** packed weights for the drafter, which could save 1 to 2 ms per round.

## Step 4: cheaper steps

A step of up to 8 tokens now reads the matrices of an expert once, for all of its tokens that chose it.

**Is it worth it?** Measured before anything was built, on 2027-01-01 with an idle Ollama:

| Tokens in the step | Reads that repeat another one | Time | If further tokens cost no work of experts |
| --- | --- | --- | --- |
| 1 | 0% | 22.0 ms | 21.9 ms |
| 2 | 21 to 24% | 25.3 ms | 22.5 ms |
| 4 | 38 to 43% | 31.6 ms | 23.2 ms |
| 8 | 52 to 55% | 45.1 ms | 25.6 ms |

The repeats are from three answers with the drafter: code, a story, and an explanation. So the experts are about 85% of the cost of a further token, and up to half of their reads are not needed.

**The function.** MLX shares a read only from 64 tokens on, so `Expert.few` is a Metal function of ours. Each of the 8 choices of each token gets its SIMD groups. A group looks for all choices of the same expert, and only the first of them works, for all of these tokens at once. Nothing has to be sorted. A token gets the same bytes in steps of 1 to 8 tokens.

| Tokens in the step | Before | After |
| --- | --- | --- |
| 1 | 22.1 ms | 22.2 ms |
| 2 | 25.5 ms | 25.3 ms |
| 4 | 31.8 ms | 29.9 ms |
| 8 | 45.2 ms | 40.3 ms |

These are the fastest of 8 rounds, in turns. **The gain is smaller than the repeats allow**, because the multiplications remain: only the reading and decoding is shared. 8 rows of a matrix per group are best for one token, and 4 for several. 2 rows were slower.

**More guesses.** A further token takes 0.12 of the time of a single one now, and `worth` counted 0.2. With the measured times it checks more guesses: 3.79 tokens per step instead of 3.66 for the agent, and 2.15 instead of 2.02 for prose.

**Whole answers**, the 15 requests of step 3 with the drafter, in the order before, after, after, before, on a quiet Mac with an idle Ollama:

| Answers | Before | After | After, without guesses |
| --- | --- | --- | --- |
| 13 of the agent | 86.0 and 86.4 per second | 90.5 and 90.8 | 41.1 and 41.2 |
| 10 of them, with the same text before and after | 89.3 and 89.7 | 94.5 and 95.0 | 41.0 and 41.1 |
| 2 for prose | 60.9 and 61.2 | 63.9 and 64.0 | 44.5 and 44.7 |

**Step 4 makes the agent 5 to 6% faster, and the drafter makes it 2.2 times as fast as without guesses.** Prose is at 1.4 times. Both prose texts changed with step 4, so its gain of 5% compares different texts, and there are only 2.

All 15 answers were the same with and without the drafter. 10 of the 15 were the same as before step 4: the function adds up in another order than MLX, so the last bits changed, and with them some answers.

**Checks:** a unit test compares the function with `gather_qmm` of MLX in both formats, for 1 to 8 tokens, and wants the same bytes for any number of tokens. The model check passes with the same limits as before.

## What we learn from blood-mlx

[blood-mlx](https://github.com/franalgaba/blood-mlx) runs another model, Qwen4-35B-A3B, in Blood with MLX. It has a DFlash2 drafter of the same form as ours: 5 layers, blocks of 8, and 16 candidates. Its licence is MIT, so code can be used with its notice. We read the code at b1bb034 and did not run it. The times are its own, on an M3 Ultra.

**To take over in step 3:**

- **The drafter costs 2.4 ms per round there**, where we assumed 5. Its hidden size is 2,048, and ours is 2,304. It packs the weights of the drafter to 4 bits when it loads them. How many right guesses that costs is not told, so we begin with the full weights and measure both.
- **The choice of candidates on the GPU:** the best 16 of each of 32 parts of the vocabulary, then the best 16 of those, and then the path through the 7 places.
- **The context of all 5 layers in one product**, because their keys and values come from the same input.
- **Copying first, and the drafter only if there is nothing to copy.** There, copying needs 3 equal tokens and 2 to guess, and pauses for 2 rounds after a round without a right guess. The best rule for us has to be measured with the drafter.

**For step 4:** with several tokens in a step, it sorts the pairs of token and expert by the expert, so that rows with the same expert are computed next to each other. A round of 8 tokens takes 19.4 ms without the drafter there, 2.1 times a single token. Ours took 2.4 times, and takes 1.8 times since step 4.

**A limit of MLX, which does not matter for us:** it hands work to the GPU early when the arrays of a batch pass a limit of megabytes, and blood-mlx avoids that. In F004 a higher limit made our program slower. Now the best of 3 runs was 43.7 tokens per second with `MLX_MAX_MB_PER_BUFFER=1000`, 43.7 with 100000, and 41.7 without. The load of the Mac was at 46. For the drafter, measured with less noise, a higher limit changed nothing.

**To do otherwise:**

- **The same answer.** It says that drafting does not change an answer. Of its 5 recorded pairs in `bench/`, `short_code` has another text with drafting than without. Our step 1 is there for that.
- **Conversations.** When it goes on from a kept prompt, its drafter begins without the tokens before. An agent does that in every step. So our caches of the drafter must be kept, saved, and taken back with the conversation.
- **Temperature.** It drafts only at temperature 0. Ours must also work above it, because 1 is the default.

## What we do not take from MTPLX

Its code. Its notice asks every product that includes it to show "Powered by MTPLX". The ideas are described there, and llama.blood and the publishers of the drafters are the sources for the formulas.
