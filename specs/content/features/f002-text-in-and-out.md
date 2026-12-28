---
title: "Text in and out"
uid: 01a2bea9-331d-7223-9350-53c3586f5c90
alias: "f002"
state: "proposed"
priority: "critical"
complexity: "medium"
epic: "e001"
date: 2026-12-28
lead: "A prompt as text, the answer as text while it is made."
dependencies: ["f001"]
acceptance:
  - text: "`mlx-blood chat MODEL_DIR \"Name three rivers in India.\"` prints the answer as text, piece by piece."
    done: false
  - text: "The token IDs of the 5 prompts in `check/ids/` are the same as those of `blood_cpp tokenize --inkling --chats`."
    done: false
  - text: "Characters that span several tokens print correctly."
    done: false
  - text: "Generation stops at the end token 200006 or at a limit that the user can set."
    done: false
file_refs: ["src/main.blood", "check/ids/"]
related: ["e001"]
---

## Overview

The program takes a JSON list of token IDs and prints one. To use it, a prompt has to be tokenized with `blood_cpp` of llama.blood and the answer decoded elsewhere. This feature adds the tokenizer and the chat format.

## What is known

- llama.blood has both in Blood: `src/ink_text.blood`, `src/ink_unicode.blood`, and `src/ink_chat.blood`, under the MIT license.
- The chat format with thinking off is `<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>`, then `<|message_user|><|content_text|>TEXT<|end_message|>`.
- With thinking off the model can still open a `<|content_thinking|>` part first. It did so on all 5 test prompts, here and in Ollama.

## Open questions

- Copy the files, or depend on llama.blood as a package? A dependency would bring its package `bcpp` and its Metal bridge along.
- Is the thinking part shown, hidden, or marked?
