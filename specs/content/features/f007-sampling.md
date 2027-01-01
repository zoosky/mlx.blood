---
title: "Sampling"
uid: 01a2c269-6a87-715b-b959-38fa8ee972e0
alias: "f007"
state: "done"
priority: "medium"
complexity: "low"
epic: "e001"
date: 2026-12-29
lead: "Draw the next token by its probability, as the makers of the model intend."
dependencies: ["f002"]
acceptance:
  - text: "`--temp T` and `--top-p P` choose how freely tokens are drawn. `--temp 0` gives the same tokens as today."
    done: true
  - text: "The same `--seed` gives the same answer twice."
    done: true
  - text: "Over many draws from fixed logits, the tokens come as often as their probabilities say. A unit test checks this without the model."
    done: true
  - text: "The speed stays within 2% of the greedy choice."
    done: true
file_refs: ["src/sampler.blood", "src/sampler_tests.blood", "src/chat.blood", "src/main.blood"]
related: ["e001", "f013"]
---

## Overview

```sh
./mlx-blood chat $M "Write a poem about a river."                     # temperature 1
./mlx-blood chat $M "Write a poem about a river." --seed 7            # the same poem each time
./mlx-blood chat $M "Write a poem about a river." --temp 0.7 --top-p 0.9
./mlx-blood chat $M "Write a poem about a river." --temp 0            # always the most likely token
```

`chat` draws each token by its probability. Before, it always took the most likely one, which gives the same text each time and can fall into loops. `check` and `generate` still do that, because their results are compared.

## Decisions

- **The default is temperature 1 and all tokens.** `generation_config.json` of the model asks for temperature 1 and names no top-p or top-k. So `chat` without options no longer gives the same answer each time.
- **First the temperature, then top-p**, as in `transformers`. The sampler of llama.blood follows llama.cpp, which has the other order, so it was not used.
- **The GPU draws.** Since [F013](/features/f013-drafting), every token gets random noise, and the highest sum of logit and noise wins (Gumbel). That gives exactly the same probabilities as the first way, which looked for the place of a random number in the summed probabilities. A drafter that knows the noise can guess the draw. Only the chosen token is copied to the CPU, as before. It sorts the tokens only for top-p.
- **The noise comes from a function of ours** of the seed, the number of the draw, and the token. The random numbers of MLX could change with an update from Homebrew, and then a seed would give another answer. A seed gives other answers than before F013.
- **`--temp 0` is the code from before**, not a very small temperature. Other temperatures go from 0.01 to 100.
- **A random seed is shown** before the answer, on stderr, so that a good answer can be made again. A conversation has one seed for all of its answers.

## Results

The comparison with `transformers` and the times are of the first way to draw. The unit tests of the probabilities pass with both.

- **Temperature 0.** The answer and the thinking of a question, 259 tokens, are the same as from the program before this change.
- **Seed.** An answer cut off at 1,200 tokens and a conversation of 3 questions were the same twice. Another seed gave another conversation.
- **Probabilities.** The unit tests draw up to 200,000 times from 5 tokens, and 4,000 times from 200,058 tokens. Each token or group of tokens comes as often as it should, within 5 standard deviations.
- **Against `transformers`.** Its temperature and top-p, applied to 200,058 made-up logits, and the same 2,000 random numbers gave the same tokens in 3 settings with top-p. With all tokens, 9 of 2,000 were others, at most 11 places away. That is the rounding of the sum in f32.
- **Speed.** A token takes about 22.4 ms. Choosing it was timed alone, on made-up logits:

| Choice | Time | More than the most likely token |
| --- | --- | --- |
| Most likely token | 0.26 ms | |
| Temperature 1 | 0.42 to 0.50 ms | 0.7% to 1.1% of a token |
| Temperature 1, top-p 0.95 | 0.62 to 0.70 ms | 1.6% to 2.0% of a token |

Whole answers had 44.7 tokens per second with the most likely token, 44.9 with temperature 1, and 44.5 with top-p. These are the best of 3 runs, because another program used the computer at the time and made some runs much slower.

## Limits

- A seed gives the same answer only with the same program, version of MLX, and kind of GPU, because rounding can change a choice. Ctrl-C changes what follows, too.
- There is no top-k, no min-p, and no penalty for repetition. The model does not ask for them.
