---
title: "Line editor"
uid: 01a2c63a-ded3-758c-ade1-f648973e715f
alias: "f008"
state: "done"
priority: "medium"
complexity: "medium"
epic: "e001"
date: 2026-12-30
lead: "Type and paste questions of any length and with any number of lines."
dependencies: ["f006"]
acceptance:
  - text: "A typed line of more than 1,023 bytes arrives whole."
    done: true
  - text: "A pasted text with several lines is one question, and nothing is sent before Enter."
    done: true
  - text: "The cursor moves by characters, words, lines, and rows, also over wide characters and emoji. Texts higher than the window work."
    done: true
  - text: "Ctrl-C and Ctrl-D work as in f006. What is typed during an answer waits for the next prompt."
    done: true
  - text: "The terminal is as before after Ctrl-D, after an error, after a kill, and while Ctrl-Z stops the program."
    done: true
  - text: "Pipes work as before."
    done: true
file_refs: ["src/editor.blood", "src/editor_tests.blood", "src/chat.blood", "check/terminal.py"]
related: ["e001", "f006"]
---

## Overview

macOS keeps a typed line until Enter, takes at most 1,023 bytes of it, and knows no text with several lines. So `chat` now takes every key itself.

| Key | Meaning |
| --- | --- |
| Enter | Sends the question |
| Alt-Enter, Ctrl-J, Shift-Enter | A new line. Shift-Enter only in terminals that tell it from Enter |
| Left, Right, Ctrl-B, Ctrl-F | By a character. With Alt or Ctrl, the arrows go by a word, as do Alt-B and Alt-F |
| Up, Down, Ctrl-P, Ctrl-N | By a row |
| Home, End, Ctrl-A, Ctrl-E | To the beginning or end of the line |
| Backspace, Delete, Ctrl-W | Deletes a character before or after the cursor, or the word before it |
| Ctrl-U, Ctrl-K | Deletes the line before or after the cursor |
| Ctrl-C | Drops the text |
| Ctrl-D | Ends the conversation if there is no text. Otherwise the same as Delete |
| Ctrl-Z | Stops the program until `fg` |

## Decisions

- **One mode for the whole conversation.** It is the mode of the terminal without line editing and without echo. Ctrl-C stays a signal, so the code that stops an answer did not change. In the raw mode that programs often use, Ctrl-C would be a key, and each change of the mode would drop what was typed during an answer.
- **No C code.** `std.sys.Tty` of Blood gives the mode back when it sets the raw one, and the editor sets that again with some bits changed. The bits are those of macOS.
- **Ctrl-Z is a key** that the program handles: it puts the terminal back, stops itself, and sets the mode again after `fg`. The first version left it to the system, and then zsh set another mode at `fg`, and the keys did nothing. During an answer it waits for the prompt.
- **Marks around pasted texts** (bracketed paste) tell a pasted end of a line from Enter. Control characters in a paste are dropped, because they could change the terminal.
- **Kill and hangup** are watched like Ctrl-C, so that the terminal is put back first. The exit code is then 1.
- **Without a terminal for input and errors, or with `TERM=dumb`**, everything is as before.

## Results

- `check/terminal.py` sent a typed line of 3,022 bytes and a pasted text of 901 lines. The program counted as many tokens as `tokenize` for the same texts.
- **Screen.** On an emulated terminal of 24 columns and 10 rows, 400 random keys gave the same screen and cursor as a separate model in Python.
- **Speed.** A pasted text of 108 KB was on the screen after 0.04 s, and a key after that took 5 ms.

## Limits

- After a change of the window's width, the text is drawn anew at the next key, and rows of the old width can stay above it.
- In a terminal without bracketed paste, a pasted text ends at its first line, as before.

## Not part of this

Earlier questions with the arrow up, search, and completion.
