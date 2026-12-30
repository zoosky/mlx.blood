# mlx.blood

Runs Inkling 2 Mini on Apple Silicon. The model is written in [Blood](https://github.com/anomalyco/blood) as array operations, and [MLX](https://github.com/ml-explore/mlx) runs them on the GPU through its C API.

It is an early version, and it has no server.

## Build

Needs a Mac with Apple Silicon, Blood 0.0.26, and Homebrew. The program takes about 25 GB of memory, and 41 GB with a text of 128,000 tokens.

```sh
brew install mlx-c
blood build mlx.main --release -o mlx-blood
./mlx-blood bridge    # a matrix product on the GPU against the CPU
blood test            # needs the GPU, but no model
./mlx-blood check $M  # the whole model against stored results of the reference, in 22 seconds. M is explained below
```

`src/package.blood` expects Homebrew in `/opt/homebrew`.

## Run

`M` is the snapshot directory of `thinkingmachines/Inkling-2-Mini` in the Hugging Face cache.

```sh
./mlx-blood chat $M                                  # a conversation
./mlx-blood chat $M "Name three rivers in India."    # one question
./mlx-blood chat $M - --system "Answer in French." < question.txt
```

The answer goes to stdout as it is made. The model thinks first, and that goes to stderr with the times, so `2>/dev/null` hides it.

| Option | Meaning |
| --- | --- |
| `-n N` | The most tokens, thinking included. 8,192 if not given |
| `--system TEXT` | Instructions that come before the question |
| `--effort NAME` | How much the model thinks: `none` (the default), `minimal`, `low`, `medium`, `high`, `xhigh`, or `max` |
| `--temp T` | How freely tokens are drawn. 1 if not given, as the makers of the model set it. 0 always takes the most likely token |
| `--top-p P` | Draws only from the most likely tokens that together reach the probability P. 1 if not given, which is all tokens |
| `--seed N` | Gives the same answer again. Without it, the seed is random and shown before the answer |

In a conversation, the model sees the questions and answers before. Enter sends a question, Ctrl-C stops an answer, and Ctrl-D ends the conversation. A question can have many lines: a pasted text stays one question, and Alt-Enter or Ctrl-J begins a new line, as does Shift-Enter in terminals that tell it from Enter. The arrows, Home, End, Ctrl-A, E, K, U, and W work as in a shell. From a pipe, every line is a question.

A question, its answer, and what came before have at most 128,000 tokens together. Reading that many takes over 9 minutes, and 32,000 take 47 seconds. All commands are listed at the top of `src/main.blood`.

## Source

| File | Content |
| --- | --- |
| `src/mlx_shim.c` | A thin C layer over mlx-c, with general array operations only |
| `src/array.blood` | Arrays in Blood, over the shim |
| `src/weights.blood` | Reads the safetensors file |
| `src/model.blood` | The model |
| `src/quant.blood` | The quantization of the expert inputs, as Metal functions |
| `src/attn.blood` | Attention and the convolutions, with Metal functions between the products |
| `src/experts.blood` | The mixture of experts, with Metal functions between the packed products |
| `src/mix.blood` | The depth mix, the norms, and the blend with a message, as Metal functions |
| `src/chat.blood` | The chat format and the command `chat` |
| `src/editor.blood` | The editor for the questions on a terminal |
| `src/sampler.blood` | Draws the next token |
| `src/request.blood` | The messages and tools of a request in the format of OpenAI, as tokens. For the server, which is not there yet |
| `src/session.blood` | Saved points in a conversation, to go on from. For the server too |
| `src/tokenizer.blood` | Text to tokens and back |
| `src/unicode.blood` | The classes of characters, written by `check/unicode.py` |
| `src/check.blood` | The check of the whole model |
| `src/decode.blood` | A decoder of the expert weights on the CPU, to check MLX |
| `check/` | Comparisons with other implementations, see its README |
| `specs/` | Goals, decisions, and results |

## Specs

Run `cd specs && accent serve` and open <https://127.0.0.1:4431>. `accent validate` checks the pages, and `accent new --path content/features feature "Title"` adds one (see `accent new --help`).

## State

- Compared with the `transformers` implementation, the logits differ no more than that implementation differs from itself when its input is disturbed slightly. This was measured without the quantization of the expert inputs, which `transformers` does not have.
- With that quantization, which is the default here, 2 of 5 prompts give the same 32 tokens as Ollama. The others part at close choices, where rounding decides.
- About 45 tokens per second on an M3 Ultra, against 42 to 69 in Ollama. After a prompt of 5,000 tokens it is 41, after 32,000 it is 33, and after 128,000 it is 18. A short prompt is read at about 1,000 tokens per second.
- Compared with the reference up to 20,480 tokens. Beyond that, one question about a text of 128,000 tokens was answered correctly.

---

The specs are made with [Accent CMS](https://accentcms.dev).
