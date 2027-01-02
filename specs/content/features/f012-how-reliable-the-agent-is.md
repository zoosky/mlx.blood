---
title: "How reliable the agent is"
uid: 01a2cd1a-b391-73e5-be7e-33c8dae67e43
alias: "f012"
state: "done"
priority: "medium"
complexity: "medium"
epic: "e001"
date: 2026-12-31
lead: "Let OpenCode do 10 small tasks with the model, and count how many it finishes and how often it gets stuck."
dependencies: ["f010", "f011"]
acceptance:
  - text: "10 different tasks run without a person, each in a project of its own in the sandbox."
    done: true
  - text: "A hidden check judges each result. It fails on the project as given, and passes with a known solution."
    done: true
  - text: "This page has the results, with the steps, the time, and the loops of each task."
    done: true
  - text: "This page says whether a guard against loops is worth building."
    done: true
file_refs: ["check/agent.py"]
related: ["e001", "f010", "f011", "f014"]
---

## Why

In [F011](/features/f011-faster-first-answers), the model got stuck in 1 of 4 sessions of OpenCode. That is too few to say whether it can be used for real work.

## Plan

`check/agent.py` starts the server, and for each task a project, the sandbox of [F010](/features/f010-coding-agent), and OpenCode. The sandbox must refuse what it should, or nothing starts. A task has 180 seconds.

A task is **solved** when its hidden check passes, whatever the agent says. A session is **stuck** when it has 5 steps in a row that do nothing, such as `true`, or that repeat the step before.

These rules are set before the first run. Each task runs once, so a single result can be chance, and 10 tasks give only a rough share.

## Results

Measured on 2026-12-31 with OpenCode 2.5.1 and the effort `none`. **All 10 tasks were solved, and no session got stuck or ran out of time.**

| Task | What the agent had to do | Solved | Steps | Time |
| --- | --- | --- | --- | --- |
| `pages` | Repair a page count that drops the last page | Yes | 6 | 31 s |
| `option` | Add an option to a program, and describe it | Yes | 8 | 45 s |
| `rename` | Rename a function and a parameter in 4 files | Yes | 6 | 44 s |
| `tests` | Write tests that find 5 planted mistakes | Yes | 6 | 54 s |
| `report` | Write a report from a CSV file with a comma in a name and an empty field | Yes | 5 | 35 s |
| `shared` | Find why two teams share their members | Yes | 5 | 31 s |
| `slow` | Make a slow function fast | Yes | 5 | 27 s |
| `duration` | Write a function from a description, with tests | Yes | 8 | 151 s |
| `javascript` | Repair a missing `await` in JavaScript | Yes | 4 | 20 s |
| `errors` | Turn tracebacks into error lines | Yes | 8 | 60 s |

Before the run, each hidden check failed on the project as given and passed with a known solution, and the sandbox refused what it should (`check/agent.py WORK_DIR selftest`).

**What this shows, and what it does not:**

- With 10 of 10, the true share of solved tasks of this kind is probably above 74% (95% confidence). It can still be well below 100%.
- The projects have 1 to 5 small files. Large projects, long sessions, and unclear tasks were not tried.
- The loop of F011 began after the sandbox had refused the `<<` of zsh. The sandbox allows it now, so this run did not test how the model deals with such a refusal.

**Again on 2027-01-02,** with the drafter and with up to 4 restarts of the server for each task ([F014](/features/f014-conversations-on-disk)): 10 of 10 solved, and none stuck.

## A guard against loops

Not worth building now, because no session needed one. The place for it would be OpenCode and not the server, which sees only single requests. If loops come back in real work, the count in `check/agent.py` finds them.
