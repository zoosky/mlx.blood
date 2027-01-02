---
title: "Conversations on disk"
uid: 01a2d21a-da4c-75b8-aaa3-a1879eb97eac
alias: "f014"
state: "done"
priority: "medium"
complexity: "medium"
epic: "e001"
date: 2027-01-01
lead: "Go on with a long conversation after a restart of the server in about a second, without reading it again."
dependencies: ["f009", "f011"]
acceptance:
  - text: "After a restart, a conversation of 40,000 tokens goes on, and the first token of the next answer comes in under 2 s."
    done: true
  - text: "The answer has the same bytes as without the restart, with and without the drafter. The check compares this."
    done: true
  - text: "After a restart, the first step of OpenCode in a known project begins its answer in under 1 s."
    done: true
  - text: "A file that is cut off, damaged, or from another model or version is not used. The server reads the prompt instead."
    done: true
  - text: "The files stay under their limit, only the user can read them, and without the option nothing is written."
    done: true
  - text: "While a conversation is saved, another answer pauses for at most 0.2 s at a time."
    done: true
file_refs: ["src/saved.blood", "src/saved_tests.blood", "src/folder.blood", "src/folder_tests.blood", "src/check.blood", "src/session.blood", "src/shelf.blood", "src/model.blood", "src/attn.blood", "src/draft.blood", "src/mlx_shim.c", "server/engine.blood", "server/main.blood", "check/server.py", "check/agent.py"]
related: ["e001", "f005", "f006", "f009", "f010", "f011", "f012", "f013"]
---

## Problem

The server keeps conversations in memory ([F011](/features/f011-faster-first-answers)). When it stops, they are gone, and the next request reads everything again. The same happens when a conversation is freed because the limit of 8 GB is reached. Reading gets slower with the length, so this hurts most in long sessions.

## Is it worth it?

Measured on 2027-01-01 on a quiet Mac, before anything was built:

| Tokens | Read again | File | Load from the disk | With SHA-256 | Write |
| --- | --- | --- | --- | --- | --- |
| 6,190 | 6.4 s | 0.4 GB | 0.14 s | 0.28 s | 0.2 s |
| 19,681 | 24.5 s | 0.9 GB | 0.22 s | 0.52 s | 0.3 s |
| 40,410 | 72.7 s | 1.5 GB | 0.37 s | 0.87 s | 0.3 s |
| 80,972 | 250 s | 2.9 GB | 0.71 s | 1.6 s | 0.5 s |

- **Reading** is the time to the first token in the server, once for each length, with source code as the text.
- **Loading** is a test program, not the server. It writes random numbers in arrays of the shapes of a saved point, reads them without the file cache of macOS, makes MLX arrays of them, and lets the GPU read all. The table has the slower of 2 rounds on the internal disk. A second SSD was about as fast. What came back was the same each time.
- **Not in the table:** finding the file, and the step for the new tokens, about 0.1 s for a short question.

**So loading is about 45 times as fast at 6,000 tokens, and 350 times at 81,000.** With SHA-256 it is 20 and 150 times.

**What that means for us today is less.** In 132 requests of our runs with OpenCode, the median was about 5,000 tokens and the longest 12,843. There a restart costs 5 to 15 s. The gain is large only for longer sessions. How often a server is restarted in the middle of one was not measured.

## What is saved

The last point of a conversation, which is the place before its last answer. The next request agrees with the conversation up to there, because most programs leave out what the model thought.

| Part | Size |
| --- | --- |
| Keys and values of the 8 visits that keep everything | 32 KB for each token |
| The last 1,023 rows of the other 40 visits, and the inputs of the convolutions | 170 MB |
| The context of the drafter, if there is one | At most 84 MB |
| The logits and the tokens | About 1 MB |

The kept beginnings are saved in the same way. Older points are not. Step 5 added the end of the conversation.

## Options for when to save

| Option | After a crash | Written |
| --- | --- | --- |
| A. After every question | Nothing is lost | About 0.35 GB for each step of an agent, so about 25 GB for 71 requests |
| B. When the server stops, and when a conversation is freed | All is lost | Little |
| C. As B, and when a conversation was not used for 30 s | Only the last steps are lost | Little more than B |

**Proposal: C.** A wears the disk for nothing, because each file replaces the one before. The 30 s are a guess.

## Design

1. **`--keep DIR`** turns it on, and `--keep-limit GB` sets the most for all files. The files that were not used for the longest time go first. Without `--keep`, nothing is written.
2. **One file for each conversation**, with a head: the format, the [mark](/glossary/terms/g013-mark) of the model, the tokens, and a checksum. It is written under another name and renamed when it is complete.
3. **Finding it:** at the start the server reads only the heads. A request goes to the place that has most of its tokens, in memory or on the disk. In memory wins unless the file has at least 1,024 tokens more, because fewer are read faster than a file is loaded.
4. **Writing in pieces** between the steps, so that other answers go on.

## Risks

- **The files hold the conversations.** The tokens are the text itself. So it is off by default, only the user can read the files, and the README has to say where they are and how to delete them.
- **Old files with a new program.** In [F013](/features/f013-drafting), step 4 changed the last bits of the numbers. A file from before would still work, but the answer would be that of neither version. So each file has the mark of the model, see step 1.
- **The checksum.** SHA-256 makes 3 GB per second here, and would take longer than the loading. Step 1 uses XXH64, which finds damage, but not somebody who changes a file on purpose.
- **Memory while loading.** The bytes are in memory twice for a moment, up to 3 GB more. Step 1 reads one array after another, so it is only the largest one, 166 MB at 81,000 tokens.

## Results of step 1

`src/saved.blood` writes the last point of a conversation to a file, and goes on from it. Measured on 2027-01-01:

| Tokens | File | Write | Load, with the checksum |
| --- | --- | --- | --- |
| 6,190 | 0.37 GB | 0.12 to 0.21 s | 0.10 to 0.12 s |
| 40,410 | 1.5 GB | 0.45 to 0.71 s | 0.45 to 0.46 s |
| 80,972 | 2.8 GB | 0.83 to 1.2 s | 0.84 to 0.85 s |

These are 3 rounds each in the code of the library, with made-up numbers and no context of the drafter, on the second SSD. The files had just been written, so macOS may have had them in memory. After a restart of the Mac, loading can take longer. To read only the head takes under 1 ms.

- **The same bytes.** `check` saves a conversation that has gone on since its point, loads it, and reads 1,323 tokens more. All logits equal those of the conversation that never left the memory, at 700 and at 1,100 tokens. With the drafter, the guesses of 20 steps are the same too.
- **The mark.** The page first had a version number here, which somebody has to remember. Now the program reads 100 fixed tokens and one more, and takes a checksum of the logits and of the version of MLX. It changes with the weights and the arithmetic by itself. It takes 0.2 s, or 1 s when it is the first thing that the program computes. It does not see a change that matters only in longer texts.
- **Files that are not used.** A unit test cuts a file at 7 places, adds a byte, and changes one bit at 16 places. Each one is refused, and the conversation in memory stays as it was.
- **Do the checks find mistakes?** 4 wrong versions were made on purpose: another input of a convolution, a window of 1,022 tokens, a wrong position for the context of the drafter, and a row less of it. The unit tests find 3 of them, one only after they were improved, and the model check finds the window.

The model check takes 132 s with the drafter, and 14 s of that are new.

## Results of step 2

`mlx-blood-server` has `--keep DIR` and `--keep-limit GB`, 20 if not given. `src/folder.blood` has the files, and `src/shelf.blood` chooses between them and the memory. Measured on 2027-01-01 with source code of 40,592 tokens as the text:

| First token of the next answer | Time |
| --- | --- |
| All is read again | 67.5 s |
| Without a restart | 0.26 s |
| After a restart, with the drafter | 0.73 s |
| After a restart, with copying, from the file that the server with the drafter wrote | 0.75 s |

Each is one run. 0.46 s of it is loading the file of 1.5 GB. It had just been written, so macOS may have had it in memory. The server takes about 5 s to start, and saved this conversation in 0.5 s when it stopped.

- **The same answer, if the thinking is left out.** Then the server goes back to the last question with and without a restart, and the answers had the same bytes, with the drafter and with copying, at 4,300 and at 40,600 tokens.
- **Maybe another answer, if everything is sent back,** the thinking too. The server that runs on has the last answer in memory, token by token. The file ends at the question, so the answer is read again, in one step. That changes the last bits of the numbers, and in the check the next answer was another one. The same happens today when a conversation is freed from memory. Step 5 changed that.
- **What is saved:** conversations and kept beginnings of at least 1,024 tokens, each in a file of its own. A file replaces those from earlier in the same conversation. If not all fit under the limit, those that were used last are saved.
- **What is deleted:** only files with names as ours, 16 digits and `.talk`. Those of another model or version are not used, and go first.
- **A damaged file** shows only when all of it is read. Then the server reads the prompt, and the other conversations stay.
- **One server for each folder.** It holds a lock on a file there, and a second one ends with a message before it loads the model.
- **Only Ctrl-C and `kill` save.** After a crash, or when the window of the terminal is closed, the conversations since the last start are lost. Step 3 changed that.
- **Do the tests find mistakes?** 5 wrong versions were made on purpose: no room made before writing, a beginning that counts as a conversation, no time set at use, an error at a damaged file, and a file that agrees only in part. The unit tests find all 5.

While a file is loaded, other answers wait, up to 0.9 s for 81,000 tokens. The acceptance has no limit for that, only for saving.

## Results of step 3

A conversation is now saved too when it was not used for 30 s, and when it has to leave the memory. The server writes a piece of about 30 ms after a step of an answer, or up to 150 ms four times per second when there are no requests.

Measured on 2027-01-02 with a conversation of 80,416 tokens, 2.8 GB, which was saved while another answer was written:

| | |
| --- | --- |
| Longest piece | 64 ms |
| Time for the whole file | 1.2 s |
| From one token to the next while it is saved | 66 to 89 ms, otherwise 23 ms |
| Longest time without text | 0.21 and 0.29 s in two runs |

The longest times are several tokens without text, as between the thinking and the answer, with a piece after each. A piece has at least one array, and the largest has 165 MB here. At 128,000 tokens it has 262 MB, which was not measured.

- **The conversation can go on while it is saved.** The writer holds the arrays, and MLX copies them when a step would write over them. A test does this, and the file has the state before.
- **A freed conversation stays in memory until its file is complete.** `--cache` does not count this. If more than a quarter of `--cache` would wait, the next one is not saved, and the server says so. That happens only when several large ones are freed at once, none of which rested for 30 s.
- **A request for a conversation that is just being saved after it was freed** waits for the file.
- **If a file cannot be written,** as on a full disk, the server says so once and goes on. It tries again after the next use of the conversation.
- **After `kill -9`,** the check finds 3 of 3 conversations again: two that had left the memory, and one that was not used for 30 s. What came after the last pause of 30 s is lost in a crash. An agent that works without such a pause for an hour loses that hour, unless its conversation had to leave the memory.
- **Do the tests find mistakes?** 5 wrong versions were made on purpose: arrays that are not held, a busy conversation that counts as unused, a freed one that is not saved, a failed one that is tried again and again, and a request that does not wait. The unit tests find all 5, the fourth only after they were improved.

## Results of step 4

`check/agent.py` has `--restart keep`. The server then stops and starts again before steps 3 and 5 of a task, before one more question in the same session, and before a new session in the same project. Measured on 2027-01-02 with OpenCode 2.5.1, the drafter, and the 10 tasks of [F012](/features/f012-how-reliable-the-agent-is):

| First token after a restart | Saved | Not saved (2 tasks) |
| --- | --- | --- |
| In the middle of a task, 19 restarts | 0.33 to 0.95 s | 5.2 to 6.2 s |
| One more question in the same session, 10 restarts | 0.38 to 0.67 s | 6.5 to 6.7 s |
| A new session in the same project, 10 restarts | 0.83 to 0.86 s | 5.8 to 5.9 s |

The time is from the request to the first text, thinking, or call that OpenCode gets. It does not have the restart itself, about 0.3 to 0.7 s to stop and 5 s to start. Two tasks with copying took 0.37 to 0.80 s.

- **All 10 tasks were solved,** and no session got stuck. OpenCode waited through each restart, because the script held its request back. Without that, its request would fail while the server is away. What OpenCode does then was not tried.
- **In a session, the time depends on what is new.** The last answer and the results of its tools are read again, 61 to 668 tokens here.
- **A new session needs to read only 13 tokens.** Most of its time is the title, which OpenCode asks for at once.
- **The sessions are short,** 4,600 to 12,800 tokens, so without files most restarts cost only 5 to 7 s. The large gain is at 40,000 tokens, see step 2. No such session was tried with OpenCode.
- **Only stopping with Ctrl-C was tried here.** These agents never rest for 30 s, so a crash in the middle of a task would lose more. See step 3.
- **OpenCode sends everything back,** so after a restart the next answer could be another one than without. Step 5 changed that.

## Results of step 5

A file now has the conversation up to its end, and what is needed to go back to the last question. After loading, both places are there, as in memory. Measured on 2027-01-02:

- **The same answer in both cases:** if a program leaves out the thinking, and if it sends everything back. The server check compares the answers with those of a server that runs on, with the drafter and with copying, at 4,300 and 4,450 tokens. `check` compares the bytes of the logits and the guesses of the drafter, from the end and from the point.
- **Less to read.** One more question in a session of OpenCode read 19 tokens after a restart, and not 131 to 374 as in step 4. The first token came after 0.28 to 0.29 s in 3 tasks, and not after 0.38 to 0.67 s. In the middle of a task it took 0.41 to 0.47 s, and in a new session 0.84 to 0.87 s. The 3 tasks were solved.
- **The files grow little.** The plan said 170 MB more. But most rows of a window are there already for the point, so only those after it are added: about 4 MB, and 0.2 MB for each token after the question. From 1,023 tokens on, it is only 32 KB for each.
- **As fast as before** at 40,592 tokens: 0.73 s to the first token after a restart with the drafter, and 0.75 s with copying.
- **Files from before are not used.** The format has another number. They are the first to be deleted.
- **Do the tests find mistakes?** 6 wrong versions were made on purpose: a window that is a row off, an input of a convolution from the wrong place, context of the drafter only for the end, a point that is not found, a request that starts at the end and not at its point, and the logits of the wrong place. The unit tests find all 6, one only after they were improved.

Points before the last one are still not saved. A request that goes back further than the last question, as after an edit, reads from the kept beginning after a restart. Without the restart it could go on from one of up to 3 older points.

## Steps

1. **Done.** Save and load a point in the library, with a check that compares bytes, and damaged files.
2. **Done.** The files of the server, with the limit, and saving when it stops.
3. **Done.** Saving when a conversation is freed or not used, in pieces.
4. **Done.** OpenCode with a restart in the middle of a session, in the sandbox of F010.
5. **Done.** The end of a conversation too, so that the answers stay the same when a program sends everything back.

## Not part of this

Saving conversations of `chat`, and going on with them on another computer.
