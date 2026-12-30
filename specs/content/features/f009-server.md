---
title: "Server"
uid: 01a2c653-df47-75bb-90c8-9000d056e7db
alias: "f009"
state: "done"
priority: "medium"
complexity: "high"
epic: "e001"
date: 2026-12-30
lead: "Let other programs on this Mac use the model, through the chat interface of OpenAI."
dependencies: ["f006", "f007"]
acceptance:
  - text: "`mlx-blood-server MODEL_DIR` answers `POST /v1/chat/completions`, whole and streamed, and the `openai` package for Python can use it for a conversation of 3 questions."
    done: true
  - text: "The tokens of a request equal those of the chat template of the model, also when it brings earlier answers without their thinking."
    done: true
  - text: "A program can offer tools, gets the calls of the model in the format of OpenAI, whole and streamed, and can send the results back. The tokens of tools, calls, and results equal those of the chat template."
    done: true
  - text: "In a conversation of 10,000 tokens, the first token after a short follow-up comes in under a second, though the program sends all of the conversation again."
    done: true
  - text: "Going on from a saved point gives the same bytes as a fresh run that read in the same steps."
    done: true
  - text: "When a program closes its connection, its answer stops within a second, and the next request begins."
    done: true
  - text: "Wrong requests get an error in the format of OpenAI and do not end the server. A website in a browser cannot use it."
    done: true
  - text: "The speed of one answer stays within 3% of `chat`."
    done: true
  - text: "`mlx-blood` itself still needs no network."
    done: true
file_refs: ["src/request.blood", "src/request_tests.blood", "src/session.blood", "src/session_tests.blood", "src/attn.blood", "src/model.blood", "src/check.blood", "check/texts.py", "check/server.py", "server/main.blood", "server/routes.blood", "server/engine.blood", "server/ask.blood", "server/reply.blood", "cli/main.blood"]
related: ["e001", "0004", "f005", "f006", "f007"]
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

**Proposal:** save the windows and the inputs of the convolutions when a question has been read, before the answer begins. That is 173 MB for each saved point. The rows of the 8 visits stay where they are and need no copy. The next request continues from the last saved point that it agrees with, and reads only the last answer and the new question. If there is none, it reads everything.

Several points of one conversation share the rows of the 8 visits, because each point is on the way to the next one. Going back to a point ends the later ones, whose rows are written over. How many to keep is open. For a program that changes between conversations, the rows of the 8 visits, 32 KB for each token, would need a copy too.

## Design

- **A program of its own**, `mlx-blood-server`, in a second package. So `mlx-blood` keeps its short list of rights, without the network. llama.blood does the same.
- **The package `http` of Blood** reads requests and writes streams. It is in the Blood repository at the version that is used here. It brings 4 more packages, for HTML, timers, and TLS. TLS is not used.
- **One thread.** The server makes a token, about 22 ms, and then looks after its connections. While a long question is read, that is every 512 tokens, about half a second in a short conversation and longer in a long one.
- **From llama.blood**, under the MIT license: the checks of requests, the format of errors, and stop texts that span several tokens. Its `server/` has 2,900 lines, but its scheduler is made for another model code and is not used.
- **Only this computer.** It listens on 127.0.0.1, by default on port 8090, because 8080 is the port of llama.blood and 11434 that of Ollama. A page in a browser can reach that address too, so the `Host` header must name the server, a request from a website is refused, and `Content-Type` must be JSON.
- **Limits of size.** A request has at most 128,000 tokens with its answer, as in `chat`, and a limited number of bytes. Only a limited number of requests wait in line.

## Steps

1. **Done.** Requests to tokens, against the template in `transformers`, with earlier answers with and without thinking, tools, calls, and results. No network.
2. **Done.** Saved points in the caches. A test compares continuing from one with a fresh start.
3. **Done.** The server for one request, whole and streamed, and its errors.
4. **Done.** Tool calls in the answer, whole and streamed.
5. **Done**, together with step 3. The line of requests, closed connections, and Ctrl-C.
6. **Done.** A test with the `openai` package, and the measurements.

Step 2 is useful without the rest: `chat` could take back a question.

## Results of steps 1 and 2

Measured on 2026-12-30:

- **Requests:** 28 requests give the tokens of the template in `transformers`, with tools, calls, results, thinking, lists of texts, and names. `check` compares them. Before the template, the program does two things that the reference does not check: the role `developer` becomes `system`, and the arguments of a call are parsed from their string. JSON is written again as Python does it, so `1e5` becomes `100000.0`.
- **On purpose not like the template:** when an ID of a call is used twice, a result gets the name of the latest call. The template would join both names. What the template leaves out in silence, such as a question without a content, is an error.
- **Saved points:** going on from one gives the same bytes as a fresh run that never saved and read in the same steps. `check` compares this at 700 and 1,800 tokens, with 2,348 tokens after each, and a unit test does it for attention at 6 positions around the end of the window. Each of 6 deliberate mistakes failed the check.
- **Time:** after 10,100 tokens, saving takes 13 ms, and going back and reading 30 new tokens 0.14 s. Reading 10,000 tokens takes 10.5 s. Saving does not slow down the tokens after it. In 100 rounds of saving at a new place and going back, with the last 2 points kept, the memory stays the same.

**The answer on a fresh server is another one.** The first plan asked for equal answers with temperature 0. That is not possible, and the saved points are not the reason. In 6 positions of a text, the continued answer equalled a fresh one for 0 to 19 tokens and then took another way. Two fresh starts that read the text in other steps equalled each other for 0 to 8. The last digits depend on the size of the steps, see [F006](/features/f006-conversations), and one close choice is enough. To get equal answers, both would have to read in the same steps: end one after each question, and always go back to the point, also when a request agrees with all of the caches. That was not tried, and it would cost time in conversations with many turns.

## Results of steps 3, 5, and 6

Measured on 2026-12-30 with `check/server.py`, which uses the package `openai` 3.77.0. Other builds were running on the Mac.

- **Answers:** with temperature 0, the server gives the text that `chat` gives, whole and as a stream. A conversation of 3 questions works, without the thinking in what the program sends back. Each question goes on from the point before.
- **Long conversations:** the first piece of a follow-up comes 0.27 s after the request, with 11,211 tokens before it.
- **Speed:** 42.8 tokens per second, and `chat` 43.3, each the best of 3 runs. One of the 3 runs of the server was at 29.8, while the load of the Mac was at 15.
- **Line:** 6 requests at once get their own answers one after another. After a program closes its connection, the next answer begins within 0.5 s, also while a long question is read.
- **Refused:** wrong JSON, too many tokens or bytes, another `Host`, any `Origin`, and other types of content. The server goes on after each.
- **Ctrl-C** ends it within about a second, also during an answer.

**The packages changed.** In Blood, a package that another one uses cannot be a program. So `src/` is now the library, and `cli/` and `server/` are the programs. `mlx-blood` is built with `blood build mlx_cli.main`, and has no function of the network in it. See [0004](/decisions/0004-a-library-and-two-programs).

**Limits:**

- Also with the effort `none`, the model sometimes thinks before it answers. A program that shows only `content` then shows nothing for a while.
- A program that does not read its answer holds up the others for up to 30 seconds, which is the limit of the package `http` for a write.
- When MLX fails during a stream, the program gets an error in the stream. Without a stream, the connection closes, because the status 200 is sent already. Neither was tried.
- After another program used the GPU with a large model, the next answer pauses once, for 2.4 to 2.8 s in 2 tries. Probably macOS has to make the 21 GB available to the GPU again. Ctrl-C waits for that step too, and then took up to 5.7 s.
- Fields that the server does not know are ignored, such as `top_k`.

## Results of step 4

Measured on 2026-12-30 with the parts `tools` and `agent` of `check/server.py`:

- **Calls:** the model calls a tool, whole and as a stream, and uses the result that comes back. Two calls in one answer work, and with `parallel_tool_calls` false there is only one. Quotes, tabs, an emoji, and the text of a special token arrive unchanged in the arguments.
- **A small agent** with 4 tools listed the files, read two, ran the tests, repaired the mistake, and ran the tests again, in 6 requests. Each request went on from the one before.
- **`tool_choice` with `none`:** the model does not see the tools. So the text before the first question changes, and a conversation that switches to `none` is read again from the start.
- **IDs of calls** contain the ID of the answer, so they differ within a conversation.

**Limits:**

- `required` and a named tool get an error. The arguments are JSON, but nobody checks them against the parameters of the tool.
- A call comes in one piece when it is complete. While the model writes a long file, the program sees nothing.
- A call that is cut off, or that is not JSON, comes as text, so that nothing is lost.
- Only this small agent was tried, and no coding agent with its long instructions and many tools.

An idea for later: a page to chat in the browser, with [blood-web](https://github.com/anomalyco/blood-web). It stands on the same package `http`, but needs Blood 0.0.28.

## Decisions

Made on 2026-12-30:

1. The server is built, though Ollama serves the model too.
2. Tool calls are part of this feature.
3. How much the model thinks is `none` by default, as in `chat`. `--effort` changes the default when the server starts, and `reasoning_effort` changes it for one request.
4. The thinking is in `reasoning_content`.

## Risks

- **Saved points can be wrong without a visible mistake.** An answer from a wrong cache still reads well. So `check` compares the bytes of the logits and not the text.
- **Blood is young.** The page of its `http` package warns that TLS and cryptography are not reviewed. This server uses neither for protection.
