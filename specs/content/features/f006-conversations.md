---
title: "Conversations"
uid: 01a2c269-6a67-71d8-963e-d1821926e41c
alias: "f006"
state: "proposed"
priority: "high"
complexity: "medium"
epic: "e001"
date: 2026-12-29
lead: "Ask again without loading the model again, and with the earlier questions and answers in view."
dependencies: ["f002"]
acceptance:
  - text: "`mlx-blood chat MODEL_DIR` without a question reads one line after another from the terminal, and answers each. The model is loaded once."
    done: false
  - text: "A follow-up question reads only its own tokens. The first token of its answer comes in under half a second."
    done: false
  - text: "The tokens of a conversation of 3 questions equal those of the chat template of the model."
    done: false
  - text: "The model answers a question that needs the answer before it."
    done: false
  - text: "Ctrl-C ends an answer and not the program. Ctrl-D ends the program."
    done: false
file_refs: ["src/chat.blood", "src/main.blood"]
related: ["e001"]
---

## Overview

`chat` answers one question and ends. Each call spends about 5 seconds on loading the model and knows nothing of the call before. This feature keeps the model and its caches between questions.

## What is known

- The caches already hold the question and the answer, so a follow-up continues where the answer ended. The end token has to go through the model too, which `chat` does not do today.
- The template writes the thinking of an earlier answer when it gets it. So keeping it in the caches is a valid conversation.
- Going back is not possible: the sliding windows and the convolutions keep only their last rows. Whatever is in the caches stays, unless a copy of them was made before.
- The effort is written once, before the first question.

## Open questions

- What happens when the conversation reaches the limit of tokens: end it, or start again with the last questions?
- Does Ctrl-C need a signal handler in the shim, or does Blood have one?

## Not part of this

A server. It has the same need for a loaded model, but brings a protocol and several users.
