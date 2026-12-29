---
title: "Text in and out"
uid: 01a2bea9-331d-7223-9350-53c3586f5c90
alias: "f002"
state: "done"
priority: "critical"
complexity: "medium"
epic: "e001"
date: 2026-12-28
lead: "A prompt as text, the answer as text while it is made."
dependencies: ["f001"]
acceptance:
  - text: "`mlx-blood chat MODEL_DIR \"Name three rivers in India.\"` prints the answer as text, piece by piece."
    done: true
  - text: "The token IDs of the 5 prompts in `check/ids/` are the same as those of `blood_cpp tokenize --inkling --chats`."
    done: true
  - text: "Characters that span several tokens print correctly."
    done: true
  - text: "Generation stops at the end token 200006 or at a limit that the user can set."
    done: true
file_refs: ["src/chat.blood", "src/tokenizer.blood", "src/unicode.blood", "src/chat_tests.blood", "check/texts.py", "check/texts.json", "check/unicode.py"]
related: ["e001"]
---

## Overview

```sh
./mlx-blood chat $M "Name three rivers in India."
./mlx-blood chat $M - --system "Answer in French." < question.txt
```

Options: `-n N` for the most tokens of the answer, `--system TEXT`, and `--effort none|minimal|low|medium|high|xhigh|max`. The answer appears as it is made. Each call loads the model, which takes about 5 seconds, and asks one question. The most likely token is always taken.

## Decisions

- **Copied, not a dependency.** `tokenizer.blood` and the chat format are adapted from llama.blood (MIT, see `THIRD_PARTY.md`), without its GGUF part. As a package it would bring its Metal bridge along.
- **The answer goes to stdout, everything else to stderr.** The thinking is marked and dim there, followed by the times. So `2>/dev/null` or a pipe gives only the answer.
- **Effort `none` is the default.** The template of the model has 0.9. Even with `none` the model thought first in every test so far.
- **The limit counts the thinking**, and is 8,192 tokens unless `-n` is given. If it comes before the answer, the program ends with exit code 1. If it cuts the answer off, a note says so.
- **Question and answer have at most 128,000 tokens together**, the most that was tried, see [F005](/features/f005-long-contexts). A longer question is an error.
- **Marks in a question stay text.** `<|end_message|>` in a question does not end it.

## The classes of characters

The split into words needs to know what a letter is. llama.blood has tables of Unicode 15.1. The `tokenizers` library, which is the reference, knows 4,302 more letters, 80 more numbers, and 51 more marks, and it takes `'ſ` for `'s`. So `check/unicode.py` asks that library about every character and writes `src/unicode.blood`. No common text is affected.

## Results

- The tokens of the 5 prompts equal those in `check/ids/`, which `blood_cpp tokenize --inkling --chats` made, and those of the chat template in `transformers`.
- The tokens of 263,712 random texts (`check/fuzz_tokens.py` with the seeds 0, 1, and 2), with every assigned character outside the large blocks among them, and of 894 source files and documents (11.5 million tokens, compared once with a script that is not kept) equal those of `tokenizers` 0.23.3. No difference was found.
- `./mlx-blood check` compares 46 texts and 14 chats of `check/texts.json` with the reference each time. `blood test` covers the split, the merges, characters that span tokens, and the parts of an answer.
- An answer with Japanese, Hindi, Arabic, a family emoji of 7 code points, and 𓀀 printed correctly. It reached a pipe in 52 pieces over 1.3 seconds.
- A question of 7,702 tokens was answered sensibly, with the first token after 8.1 seconds. F005 has the comparison with the reference at this length.

## Left for later

- Sampling, see [F007](/features/f007-sampling), and conversations, see [F006](/features/f006-conversations).
- Tools and images.
