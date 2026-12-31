---
title: "Faster first answers"
uid: 01a2cb83-bbdb-7378-ae0d-2b32cb8b006f
alias: "f011"
state: "done"
priority: "medium"
complexity: "high"
epic: "e001"
date: 2026-12-31
lead: "Begin the first answer of a coding agent in about 4 seconds instead of 6 to 9, and in under one when the agent was used before."
dependencies: ["f009", "f010"]
acceptance:
  - text: "While the title of a session is written, the first token of another request comes at most 1 s later than without the title."
    done: true
  - text: "A second session of OpenCode in the same project begins its first answer in under 1 s, with the title request."
    done: true
  - text: "Two conversations that take turns both go on from their points, and neither reads its earlier messages again."
    done: true
  - text: "Changing between conversations gives the same bytes as each one alone, read in the same steps. `check` compares this."
    done: true
  - text: "The memory for conversations has a limit, and stays under it in 100 changes between conversations."
    done: true
  - text: "One answer alone is as fast as before, within 3%."
    done: true
file_refs: ["server/engine.blood", "src/session.blood", "src/model.blood", "src/attn.blood", "src/shelf.blood", "src/shelf_tests.blood", "src/check.blood", "check/server.py"]
related: ["e001", "f009", "f010"]
---

## Problem

In [F010](/features/f010-coding-agent), the first answer of OpenCode began after 6.3 and 9.2 s. Two things take that time:

| Part | Time | Why |
| --- | --- | --- |
| The title of the session | 2.3 and 5.1 s | OpenCode asks for it first. The server ends one answer before it begins the next |
| Reading about 4,600 tokens | About 4 s | Instructions and tools of OpenCode |

The second part is mostly repeated work. In two sessions in the same project, the instructions and the tools were equal, and only the question differed. The instructions contain the directory and the date, so they change with the project and the day.

There is one place for a conversation in the caches. Any other request, such as a title, clears it. If a program asks something else in the middle of a long session, all of the session is read again.

## Options

| Option | First session | Later sessions | Effort |
| --- | --- | --- | --- |
| A. Short requests first | As now. The title is the short one, and it comes first | As now | Small |
| B. OpenCode without titles | About 4 s | About 4 s | None here, but it helps only OpenCode, and was not tried |
| C. Taking turns between answers | About 4 s | About 4 s | Medium |
| D. Keeping the beginning of a conversation | 6 to 9 s | Title, then under 1 s | Medium |
| C and D | About 4 s | Under 1 s | Medium |
| E. Several answers in one step | About 4 s or more | As now | High. Attention, experts, and caches work on one stream |

The times are calculated from the measurements of F010, not measured. E is the only one that makes more tokens per second in total. It is for several agents at once, and not needed here.

**Proposal: C and D.** Both need the same first step, which is more than one conversation in memory.

## Design

1. **Several conversations.** Each has its own caches and points. A request goes to the one that it agrees with most. If none agrees, it gets a new one, and the one that was not used for the longest time is freed when the limit is reached.
2. **Taking turns.** After each step the server chooses who is next, see the results.
3. **Keeping the beginning.** When the server has read up to the first question, and that is at least 1,024 tokens, it keeps a copy of the caches there. A new conversation with the same beginning starts from a copy of that. The server keeps up to 4 beginnings, each at most a quarter of the limit, and frees them like conversations.

**Memory:** the 8 visits that keep everything need 32 KB for each token, and a point 173 MB. So a kept beginning of 4,600 tokens takes about 320 MB. A conversation of 100,000 tokens takes 3.3 GB and its points. The limit has to count bytes, and not conversations.

## Results of step 1

Measured on 2026-12-31:

- **A change between conversations costs nothing that can be measured.** With two conversations of about 4,100 tokens, a token took 23.8 ms when they took turns after every token, and 24.2 ms in one conversation. Each is the mean of 5 rounds of 100 tokens, on a busy Mac.
- **They do not mix.** `check` lets two conversations change after every step, past the window of 1,023 tokens, and then goes back in each. All bytes equal those of each one alone. A version that sent every request to the first conversation failed the check, and one that chose the shorter match failed a unit test.
- **In the server,** two conversations of 3 questions in turn each went on from their own point, and each knew its own name.

## Results of steps 2 and 3

Measured on 2026-12-31. Other programs used the Mac heavily, with a load of up to 60.

- **First answer:** the first two requests of OpenCode from F010 were sent again, as it sent them, at the same time.

| Session | Without the title | With the title | F010, with the title |
| --- | --- | --- | --- |
| 1 | 5.0 s | 5.6 s | 9.2 s |
| 2 | 5.1 s | 5.6 s | 6.3 s |

- The title costs 0.5 s now, and not 2.3 to 5.1 s. Reading took 5 s and not the 4 s of the plan, probably because of the load.
- **Turns:** a step is a token or 512 tokens of a prompt, and the request that waited longest is next. Up to 4 answers are written in turn. Only the oldest unread prompt is read. While one of 4,966 tokens was read, another answer paused for 0.5 to 0.8 s at a time, and reading took 0.3 to 0.9 s longer than alone.
- **Nothing mixes:** three answers at once are the same as each alone.
- **One answer alone** is as fast as `chat`: 43.8 and 43.7 tokens per second.
- **An error ends only its own answer.** In a copy that failed on purpose, the other answer stayed the same. The program gets the error in a stream, and a closed connection otherwise.
- **The limit** is 8 GB, and `--cache GB` changes it. The conversations that were not used for the longest time go first, and never one in which an answer is written. A request that does not fit next to those waits. 100 new conversations under a limit of 1.5 GB stayed below it, and the count of the bytes equals that of MLX within 30 MB.

**Two mistakes of before came out of that count:**

- Each new conversation left 3 MB for ever, because its empty buffers were not freed.
- After reading a prompt, the last 3 rows for the convolutions held the buffers of the whole step, 440 MB until the next token.

**Limits:**

- One conversation alone can go above the limit, when it is long enough.
- Answers in turn share the speed. With two, each has about half.
- A program that does not read its answer should no longer hold up the others. That was not tried.

## Results of steps 4 and 5

Measured on 2026-12-31:

| First step of OpenCode, about 4,600 tokens | Without the title | With the title |
| --- | --- | --- |
| First session | 4.8 s | 5.6 s |
| Second session, with another question | 0.25 s | 0.83 s |

These are the recorded requests again. With OpenCode itself in the sandbox, the server measured 4.9 s for the first session and 0.2 s for the second, each with the title.

- **The same bytes.** A step always ends where the first question begins, whether the beginning is kept or not. So both ways take the same steps, and `check` compares them. It found a mistake in the first version, whose copies had a row too many for the convolutions.
- **The beginning changes** with the directory, the date, and the tools. Then it is read again once.
- **The first session** is not faster than reading allows, about 5 s.

**The second session of OpenCode did not finish its task.** The sandbox refused a `<<` text of zsh, and then the model ran commands such as `true` in 37 steps, while it thought that it should use the tool `edit`, until the time was over. The method was right, but its tests were missing. The server is not the reason as far as this can show it: the same 4 requests give the same answers with temperature 0 with a kept beginning and without. With 16 seeds, 11 of 16 answers were such commands on a fresh server, and 14 and 11 after other requests. More thinking did not help, with `low` or `medium`. Ollama 0.40.25 does the same with the same model:

| Useless commands in 16 answers | This server | Ollama |
| --- | --- | --- |
| After the refusal | 14 | 14 |
| In the loop | 10 | 13 |

Both read the same number of tokens, and with temperature 0 both began 3 requests with the same command. So it is the model that gets stuck here, and not this program. The history of these requests came from this server, so the test says nothing about how often such a loop begins. In [F010](/features/f010-coding-agent) the same task worked.

## Risks

- **Mixed conversations.** A mistake here would give one program the text of another. So the check compares bytes, with two conversations that change after every step.
- **Speed.** A change between conversations could have cost time. Step 1 measured that it does not.

## Steps

1. **Done.** Several conversations in memory, with the check, and the cost of a change.
2. **Done.** The limit for the memory.
3. **Done.** Taking turns.
4. **Done.** Keeping the beginning.
5. **Done.** OpenCode again, in the sandbox of F010.
