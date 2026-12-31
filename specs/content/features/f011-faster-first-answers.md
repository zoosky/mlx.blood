---
title: "Faster first answers"
uid: 01a2cb83-bbdb-7378-ae0d-2b32cb8b006f
alias: "f011"
state: "in_progress"
priority: "medium"
complexity: "high"
epic: "e001"
date: 2026-12-31
lead: "Begin the first answer of a coding agent in about 4 seconds instead of 6 to 9, and in under one when the agent was used before."
dependencies: ["f009", "f010"]
acceptance:
  - text: "While the title of a session is written, the first token of another request comes at most 1 s later than without the title."
    done: false
  - text: "A second session of OpenCode in the same project begins its first answer in under 1 s, with the title request."
    done: false
  - text: "Two conversations that take turns both go on from their points, and neither reads its earlier messages again."
    done: true
  - text: "Changing between conversations gives the same bytes as each one alone, read in the same steps. `check` compares this."
    done: true
  - text: "The memory for conversations has a limit, and stays under it in 100 changes between conversations."
    done: false
  - text: "One answer alone is as fast as before, within 3%."
    done: false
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
2. **Taking turns.** After each step the server chooses who is next. A request that has no token yet goes before those that write already. Among the others, each gets a token in turn. While two answers are written, each has half of the speed.
3. **Keeping the beginning.** A point is saved where the first question begins, after the instructions and tools, if that is at least 1,024 tokens. A new conversation with the same beginning starts from a copy of it.

**Memory:** the 8 visits that keep everything need 32 KB for each token, and a point 173 MB. So a kept beginning of 4,600 tokens takes about 320 MB. A conversation of 100,000 tokens takes 3.3 GB and its points. The limit has to count bytes, and not conversations.

## Results of step 1

Measured on 2026-12-31:

- **A change between conversations costs nothing that can be measured.** With two conversations of about 4,100 tokens, a token took 23.8 ms when they took turns after every token, and 24.2 ms in one conversation. Each is the mean of 5 rounds of 100 tokens, on a busy Mac.
- **They do not mix.** `check` lets two conversations change after every step, past the window of 1,023 tokens, and then goes back in each. All bytes equal those of each one alone. A version that sent every request to the first conversation failed the check, and one that chose the shorter match failed a unit test.
- **In the server,** two conversations of 3 questions in turn each went on from their own point, and each knew its own name.

The server holds 2 conversations until step 2 limits the bytes. That is enough for an agent and its title: the title no longer clears the conversation of the agent. Two conversations of 100,000 tokens would need about 8 GB with their points.

It still ends one answer before it begins the next, so the first answer of OpenCode is not faster yet.

## Risks

- **Mixed conversations.** A mistake here would give one program the text of another. So the check compares bytes, with two conversations that change after every step.
- **Speed.** A change between conversations could have cost time. Step 1 measured that it does not.
- **Waiting.** A long question of one program stops the answers of the others until it is read, about 47 s for 32,000 tokens. Then turns are needed there too, for example a token for the others after each 512 tokens.

## Steps

1. **Done.** Several conversations in memory, with the check, and the cost of a change.
2. The limit for the memory.
3. Taking turns.
4. Keeping the beginning.
5. OpenCode again, in the sandbox of F010.
