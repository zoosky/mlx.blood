---
title: "Conversations"
uid: 01a2c269-6a67-71d8-963e-d1821926e41c
alias: "f006"
state: "done"
priority: "high"
complexity: "medium"
epic: "e001"
date: 2026-12-29
lead: "Ask again without loading the model again, and with the earlier questions and answers in view."
dependencies: ["f002"]
acceptance:
  - text: "`mlx-blood chat MODEL_DIR` without a question reads one line after another from the terminal, and answers each. The model is loaded once."
    done: true
  - text: "A follow-up question reads only its own tokens. The first token of its answer comes in under half a second."
    done: true
  - text: "The tokens of a conversation of 3 questions equal those of the chat template of the model."
    done: true
  - text: "The model answers a question that needs the answer before it."
    done: true
  - text: "Ctrl-C ends an answer and not the program. Ctrl-D ends the program."
    done: true
file_refs: ["src/chat.blood", "src/main.blood", "src/chat_tests.blood", "check/texts.py", "check/terminal.py"]
related: ["e001"]
---

## Overview

```sh
./mlx-blood chat $M
printf 'Name a river in India.\nHow long is it?\n' | ./mlx-blood chat $M
```

Every line is a question. The model is loaded once, and its caches keep the conversation, so a follow-up reads only its own tokens. The options are those of a single question. `-n` counts for each answer.

## Decisions

- **The caches keep everything**, the thinking too. The template writes the thinking of an earlier answer when it gets it, so this is a valid conversation. Going back is not possible, because the sliding windows and the convolutions keep only their last rows.
- **What the caches do not have yet comes with the next question.** That is the last token of an answer, which was chosen but never read.
- **An answer that stops early is closed as the template would close it**, after Ctrl-C and at the limit of `-n`. The model then sees a short answer and not a broken one.
- **Ctrl-C while a question is read** ends the question there. The model has seen its beginning, and a note says how much. This is checked every 512 tokens.
- **A full conversation does not forget.** At 128,000 tokens a question is refused with a note. To drop the oldest part, everything after it would have to be read again.
- **Ctrl-C at the prompt** drops the line and says that Ctrl-D ends the conversation. So a Ctrl-C that comes just after the end of an answer does not lose the conversation.
- **From a pipe, Ctrl-C ends the program**, and a question that does not fit is an error.
- **No C code.** Blood has `std.sys.Signals` and `std.sys.Poll`. The package now needs the capability `.Process` for the signals.

## Results

- **Tokens.** 2 conversations of 3 questions, one of them with thinking, have the tokens of the chat template in `transformers`. `./mlx-blood check` compares them each time, with every answer stopped just before its end, so that the closing is tested too.
- **Time.** The first token of an answer to a short follow-up came after 0.1 s, in every test.
- **Memory of the conversation.** After "Name a river in India." the model answered "How long is it?" with the length of the Ganges, and then repeated the first question. It named the number at which Ctrl-C had stopped its counting.
- **Terminal.** `check/terminal.py` tests Ctrl-C at the prompt, in the thinking, in the answer, and while a text is read, and Ctrl-D.

### Short steps over the caches

A follow-up is a short step at any position, which no check had before. A copy that reads in steps of 37 tokens instead of 512 passed all comparisons but one: the long text with quantized inputs had 0.0415, and the limit is 0.038. Two measurements explain it:

- **The same inputs give the same results.** All 48 visits of 1,036 tokens in steps of 37 were computed again in one step. The experts differ in 4 of 49,728 rows by more than 1%, and attention in none. The start of a step is no different from its end.
- **It was an unlucky run.** On 4,096 tokens with quantized inputs, 6 runs with slightly disturbed embeddings gave:

| Tokens per step | Not disturbed | Disturbed, mean | Disturbed, range |
| --- | --- | --- | --- |
| 512 | 0.0301 | 0.0309 | 0.0292 to 0.0330 |
| 37 | 0.0364 | 0.0315 | 0.0307 to 0.0328 |

So single runs of the quantized model vary more than those without quantization, and one run above that limit is not a mistake yet.

## Limits

- A line on a terminal had at most 1,023 bytes, and a pasted text with several lines became several questions. F008 solves both.
- A conversation cannot be saved, or gone back in. [F014](/features/f014-conversations-on-disk) proposes saving for the server.
- No conversation near 128,000 tokens was held. The refusal was tested with a limit of 300.

## Not part of this

A server. It has the same need for a loaded model, but brings a protocol and several users. It became [F009](/features/f009-server), which can also go back to a saved point.
