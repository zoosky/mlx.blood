# mlx.blood

Runs Inkling 2 Mini on Apple Silicon. The model is written in [Blood](https://github.com/anomalyco/blood) as array operations, and [MLX](https://github.com/ml-explore/mlx) runs them on the GPU through its C API.

It is an early version. `mlx-blood` answers in the terminal, and `mlx-blood-server` serves other programs on this Mac.

## Build

Needs a Mac with Apple Silicon, Blood 0.0.26, and Homebrew. The program takes about 25 GB of memory, and 41 GB with a text of 128,000 tokens.

```sh
brew install mlx-c
blood build mlx_cli.main --release -o mlx-blood
blood build mlx_server.main --release -o mlx-blood-server
./mlx-blood bridge    # a matrix product on the GPU against the CPU
blood test            # needs the GPU, but no model
./mlx-blood check $M  # the whole model against stored results of the reference, in about 2 minutes. M is explained below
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
| `--draft WAY` | How the program guesses the next tokens, which it then checks in one step. That changes the speed, and not the answer. `copy` (the default) copies from the text so far, `none` does not guess, and a folder is that of the drafter, see below |

In a conversation, the model sees the questions and answers before. Enter sends a question, Ctrl-C stops an answer, and Ctrl-D ends the conversation. A question can have many lines: a pasted text stays one question, and Alt-Enter or Ctrl-J begins a new line, as does Shift-Enter in terminals that tell it from Enter. The arrows, Home, End, Ctrl-A, E, K, U, and W work as in a shell. From a pipe, every line is a question.

A question, its answer, and what came before have at most 128,000 tokens together. Reading that many takes over 9 minutes, and 32,000 take 47 seconds. All commands are listed at the top of `src/main.blood`.

### Faster with a drafter

[DFlash2](https://huggingface.co/incoai/Inkling-2-Mini-DFlash2) is a small model that guesses what Inkling 2 Mini will write. It takes 990 MB, and is not part of this repository.

```sh
hf download incoai/Inkling-2-Mini-DFlash2            # shows the folder, D below
./mlx-blood chat $M --draft $D
./mlx-blood-server $M --draft $D
```

On an M3 Ultra, the answers of a coding agent came at 91 tokens per second instead of 41, and prose at 64 instead of 45. The answers were the same.

## Server

```sh
./mlx-blood-server $M                                # http://127.0.0.1:8090/v1, until Ctrl-C
curl http://127.0.0.1:8090/v1/chat/completions -H 'Content-Type: application/json' \
  -d '{"messages": [{"role": "user", "content": "Name three rivers in India."}]}'
```

It has the chat interface of OpenAI, whole and streamed, for programs on this Mac only. A program needs the address with `/v1` and any key. Up to 4 answers are written in turn, and more requests wait. When a program sends a conversation again with one more question, only the new part is read. The same is true for instructions and tools of at least 1,024 tokens that several conversations begin with.

| Option | Meaning |
| --- | --- |
| `--port N` | 8090 if not given |
| `--effort NAME` | How much the model thinks when a request has no `reasoning_effort`. `none` if not given |
| `--draft WAY` | How it guesses tokens, see above |
| `--cache GB` | The most memory for conversations, so that they need not be read again. 8 if not given |
| `--keep DIR` | Saves conversations in this folder, see below. Nothing is saved without it |
| `--keep-limit GB` | The most space for these files. 20 if not given. Those that were not used for the longest time are deleted first |

The thinking comes in `reasoning_content`. Tools work, with `tool_choice` as `auto` or `none`. What would change the answer and is not supported, such as `n`, `response_format`, or a forced call, gets an error. Unknown fields are ignored. The coding agent OpenCode works with it, see [F010](specs/content/features/f010-coding-agent.md) for its settings. It takes as much memory as `mlx-blood`, and the conversations. A single long one can go above the limit of `--cache`. Do not run both next to other large models.

### Going on after a restart

```sh
./mlx-blood-server $M --keep ~/.mlx-blood            # makes the folder if it is missing
```

The server then saves conversations of at least 1,024 tokens: when they were not used for 30 seconds, when they have to leave the memory, and when it stops. After the next start they go on from there. On an M3 Ultra, a conversation of 40,000 tokens went on after 0.7 s instead of 68 s. A file has 0.3 to 3 GB. After a crash, or when the window of the terminal is closed, a conversation goes on from its last pause of 30 seconds. An agent that works without such a pause is not saved in that time.

**The files contain your conversations**, and they are not encrypted. Only your user can read them. To delete them, stop the server and delete the folder.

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
| `src/guesser.blood` | Guesses the next tokens from the text so far |
| `src/draft.blood` | Guesses the next tokens with the drafter DFlash2 |
| `src/request.blood` | The messages and tools of a request in the format of OpenAI, as tokens |
| `src/session.blood` | Saved points in a conversation, to go on from |
| `src/shelf.blood` | Several conversations in memory, and which one a request goes to |
| `src/saved.blood` | A conversation in a file |
| `src/folder.blood` | The files of a folder, under a limit |
| `cli/` | The program `mlx-blood`, which has no right to the network |
| `server/` | The program `mlx-blood-server` |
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
- About 45 tokens per second on an M3 Ultra without guesses, against 42 to 69 in Ollama. After a prompt of 5,000 tokens it is 41, after 32,000 it is 33, and after 128,000 it is 18. A short prompt is read at about 1,000 tokens per second.
- Compared with the reference up to 20,480 tokens. Beyond that, one question about a text of 128,000 tokens was answered correctly.

## License

MIT, see [LICENSE](LICENSE). Parts are adapted from llama.blood, also under MIT, see [THIRD_PARTY.md](THIRD_PARTY.md).

---

The specs are made with [Accent CMS](https://accentcms.dev).
