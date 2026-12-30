---
title: "Server"
uid: 01a2c653-df47-75bb-90c8-9000d056e7db
alias: "f009"
state: "in_progress"
priority: "medium"
complexity: "high"
epic: "e001"
date: 2026-12-30
lead: "Let other programs on this Mac use the model, through the chat interface of OpenAI."
dependencies: ["f006", "f007"]
acceptance:
  - text: "`mlx-blood-server MODEL_DIR` answers `POST /v1/chat/completions`, whole and streamed, and the `openai` package for Python can use it for a conversation of 3 questions."
    done: false
  - text: "The tokens of a request equal those of the chat template of the model, also when it brings earlier answers without their thinking."
    done: false
  - text: "A program can offer tools, gets the calls of the model in the format of OpenAI, whole and streamed, and can send the results back. The tokens of tools, calls, and results equal those of the chat template."
    done: false
  - text: "In a conversation of 10,000 tokens, the first token after a short follow-up comes in under a second, though the program sends all of the conversation again."
    done: false
  - text: "With temperature 0, an answer that continues from a saved point equals the answer to the same request on a fresh server."
    done: false
  - text: "When a program closes its connection, its answer stops within a second, and the next request begins."
    done: false
  - text: "Wrong requests get an error in the format of OpenAI and do not end the server. A website in a browser cannot use it."
    done: false
  - text: "The speed of one answer stays within 3% of `chat`."
    done: false
  - text: "`mlx-blood` itself still needs no network."
    done: false
file_refs: []
related: ["e001", "f005", "f006", "f007"]
---

## Is it worth it?

Ollama serves the same model on the same Mac today. Version 0.40.25 lists text, tools, thinking, and images for it, it has the same interface, and in [F004](/features/f004-speed) it was as fast as this program or faster. **For somebody who only wants to use the model from other programs, Ollama is enough.**

A server of our own is worth it for these reasons:

- The model is compared with the reference, and `check` repeats that after each change.
- All of it is in Blood and small enough to change, for example for several agents on one prompt, which is why llama.blood exists.

Both servers at once take about 47 GB, so one of them should be stopped.

## Scope

| Part | In this feature | Why |
| --- | --- | --- |
| `POST /v1/chat/completions`, whole and streamed | Yes | What most programs use |
| `GET /v1/models`, `GET /health` | Yes | Programs ask for them first |
| Continuing a conversation without reading it again | Yes | Without it, each question in a conversation of 32,000 tokens would wait 47 s |
| One answer at a time, others wait in line | Yes | Several at once need changes to the model |
| Tool calls | Yes | Coding agents need them |
| `POST /v1/messages` of Anthropic | Later | The interface of OpenAI comes first |
| Several answers at once | Later | Attention, experts, and caches all work on one stream now |
| Images, embeddings, access from other computers | No | |

## What a request can say

- `messages` with the roles `system`, `developer`, `user`, `assistant`, and `tool`, with text only. Images get an error with status 400, and are not left out in silence.
- `tools`, and `tool_choice` with `auto` or `none`. Forcing a call would need a limit on which tokens can be drawn, so `required` and a named tool get an error.
- `stream`, `stream_options.include_usage`, `max_tokens` and `max_completion_tokens`, `temperature`, `top_p`, `seed`, `stop`, and `reasoning_effort`. Without the last one, the default of the server counts, which is `none` unless `mlx-blood-server --effort NAME` sets another.
- `n` above 1, `logprobs`, and `response_format` other than text get an error.

The thinking comes in the field `reasoning_content`, never in `content`. OpenAI has no such field. The name is that of llama.cpp and of the chat template of the model. Ollama calls it `reasoning`.

## The hard part: continuing a conversation

A program sends the whole conversation with each question, and most leave out the thinking of earlier answers. So the new request equals the old one only up to the beginning of the last answer. The caches are past that point, and [F006](/features/f006-conversations) found that they cannot go back:

- 8 of the 48 visits keep all keys and values. They can go back, by using fewer rows.
- 40 visits keep a window of 1,023 rows, and all keep the last 3 inputs of their convolutions. What left the window is gone.

**Proposal:** save the windows and the inputs of the convolutions when a question has been read, before the answer begins. By the sizes in the source, that is 170 MB for each saved point. The rows of the 8 visits stay where they are and need no copy. The next request continues from the last saved point that it agrees with, and reads only the last answer and the new question. If there is none, it reads everything.

How many points to keep is open. One is enough for one conversation. A few more help when a program changes between conversations or asks a side question, but then the rows of the 8 visits, 32 KB for each token, need a copy too.

## Design

- **A program of its own**, `mlx-blood-server`, in a second package. So `mlx-blood` keeps its short list of rights, without the network. llama.blood does the same.
- **The package `http` of Blood** reads requests and writes streams. It is in the Blood repository at the version that is used here. It brings 4 more packages, for HTML, timers, and TLS. TLS is not used.
- **One thread.** The server makes a token, about 22 ms, and then looks after its connections. While a long question is read, that is every 512 tokens, about half a second in a short conversation and longer in a long one.
- **From llama.blood**, under the MIT license: the checks of requests, the format of errors, and stop texts that span several tokens. Its `server/` has 2,900 lines, but its scheduler is made for another model code and is not used.
- **Only this computer.** It listens on 127.0.0.1, by default on port 8090, because 8080 is the port of llama.blood and 11434 that of Ollama. A page in a browser can reach that address too, so the `Host` header must name the server, a request from a website is refused, and `Content-Type` must be JSON.
- **Limits of size.** A request has at most 128,000 tokens with its answer, as in `chat`, and a limited number of bytes. Only a limited number of requests wait in line.

## Steps

1. Requests to tokens, against the template in `transformers`, with earlier answers with and without thinking, tools, calls, and results. No network.
2. Saved points in the caches. A test compares continuing from one with a fresh start.
3. The server for one request, whole and streamed, and its errors.
4. Tool calls in the answer, whole and streamed.
5. The line of requests, closed connections, and Ctrl-C.
6. A test with the `openai` package, and the measurements.

Step 2 is useful without the rest: `chat` could take back a question.

## Decisions

Made on 2026-12-30:

1. The server is built, though Ollama serves the model too.
2. Tool calls are part of this feature.
3. How much the model thinks is `none` by default, as in `chat`. `--effort` changes the default when the server starts, and `reasoning_effort` changes it for one request.
4. The thinking is in `reasoning_content`.

## Risks

- **Saved points can be wrong without a visible mistake.** An answer from a wrong cache still reads well. So step 2 needs a comparison of the logits and not of the text.
- **Rounding.** Continuing reads the tokens in other steps than a fresh start, and F006 found that this changes the last digits. The same answer with temperature 0 may then not be possible at every close choice. Step 2 will show whether that criterion has to become a limit on the difference.
- **Blood is young.** The page of its `http` package warns that TLS and cryptography are not reviewed. This server uses neither for protection.
