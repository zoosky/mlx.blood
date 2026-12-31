---
title: "A real coding agent"
uid: 01a2c924-d6f7-76c7-83dd-6b8abcadb169
alias: "f010"
state: "done"
priority: "medium"
complexity: "medium"
epic: "e001"
date: 2026-12-30
lead: "Use the server with a coding agent that people use, and find out what is missing."
dependencies: ["f009"]
acceptance:
  - text: "OpenCode works with `mlx-blood-server` without changes to OpenCode."
    done: true
  - text: "It repairs a program with a failing test, and adds a function with a test, in a project of a few files."
    done: true
  - text: "Each step after the first goes on from a saved point, and its first token comes in under 2 seconds."
    done: true
  - text: "Fields that OpenCode sends and the server refuses or ignores are listed here."
    done: true
  - text: "The agent cannot write outside its project, read personal files, or reach the network beyond the server. This is tested before the model gets a shell."
    done: true
file_refs: []
related: ["e001", "f009", "f011"]
---

## Why

The agent in `check/server.py` has 4 tools and one line of instructions. A real one sends thousands of tokens of instructions, many tools with nested parameters, and fields that the server may not know.

## Plan

1. A sandbox of macOS (`sandbox-exec`) around OpenCode, with tests of what it must refuse.
2. The requests of OpenCode are recorded, to see their fields and sizes.
3. Two tasks in a project made for this: repair a mistake, and add a function with a test.
4. What fails is repaired here if it is small. Otherwise it becomes a feature or a limit.

## The sandbox

An agent runs commands that the model chose. So OpenCode runs with a home directory of its own, may write only there and in the project, may not read the home directory of the user or other volumes, and may connect only to the port of the server and to 8092, where OpenCode's own server listens in the same sandbox.

12 harmless commands tested it before the model got a tool: reading and writing outside, also through a link, other volumes, the internet, the port of Ollama, and `launchctl` were refused. The keychain, the clipboard, and the screen were not tried.

## Results without shell and edits

Measured on 2026-12-30 with OpenCode 2.5.1. Its permissions allowed only `read`, `glob`, and `grep`. The task was to explain why a test fails in a project of 4 files.

- **It works unchanged.** In 4 steps with 8 calls the model read the files, named the mistake, and gave a line that is right for 5 prices.
- **Fields:** `model`, `messages`, `tools`, `stream`, `stream_options`, and `max_completion_tokens`. The server knows them all. In `tools`, `strict` is false and has no effect. OpenCode sends the thinking back in `reasoning_content`.
- **Size:** the first request had 1,353 tokens with these 3 tools. With all tools it will be more.
- **Steps:** the later 3 went on from a point, with the first token after 0.19 to 0.74 s.
- **The first step waited 5.8 s.** OpenCode asks for a title of the session at the same time, and the server answers one request after another.

## Results with shell and edits

Measured on 2026-12-31, with `--auto`, so nobody approved the single steps. `webfetch`, `websearch`, and `subagent` were denied. Each task ran once, on a project of 4 files.

| Task | Requests | Result |
| --- | --- | --- |
| Repair the mistake behind a failing test | 11 | Right, all tests pass |
| Add `Cart.remove` with 2 tests | 11 | Right, also in a test that the model did not see |

- **Tokens:** the first request had about 4,600 tokens with 9 tools, and the last ones about 7,000 to 7,600.
- **Later steps** went on from a point each time, with the first token after 0.09 to 0.49 s, at 30 to 41 tokens per second.
- **The first step** waited 6.3 and 9.2 s: about 4 s to read, and before it the title of the session, 2.3 and 5.1 s. [F011](/features/f011-faster-first-answers) is about that.
- **No request was refused,** and the fields were the same as before.
- **The sandbox was in the way** a few times. The model wanted to write in `/tmp`, and zsh keeps the text of `<<` there too. Both were refused, and the model found another way.

## Use it

Start `mlx-blood-server`, and put this in `~/.config/opencode/opencode.json`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "model": "local/inkling",
  "providers": {
    "local": {
      "name": "mlx.blood",
      "package": "@opencode/ai/providers/openai-compatible",
      "settings": { "baseURL": "http://localhost:8090/v1", "apiKey": "none" },
      "models": {
        "inkling": {
          "modelID": "inkling-2-mini",
          "capabilities": { "tools": true, "input": ["text"], "output": ["text"] },
          "limit": { "context": 128000, "output": 16000 },
          "compatibility": { "reasoningField": "reasoning_content" }
        }
      }
    }
  }
}
```

## Limits

- Two small tasks say little about large projects, or about long sessions. When the second one ran again for [F011](/features/f011-faster-first-answers), the model got stuck and did not finish it.
- The interactive interface of OpenCode was not tried, only `opencode run`.
- The title of a session holds up the first answer, because OpenCode asks for it first and the server ends one answer before it begins the next.
