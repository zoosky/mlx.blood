---
title: "A library and two programs"
uid: 01a2c8f6-b323-7009-845f-d174651d7cb7
alias: "0004"
state: "accepted"
date: 2026-12-30
lead: "The model is a library. The terminal program and the server are packages of their own, and only the server may use the network."
epic: "e001"
file_refs: ["workspace.blood", "src/package.blood", "cli/package.blood", "server/package.blood"]
related: ["e001", "f009"]
---

## Context and Problem Statement

The server needs the network and the package `http`. `mlx-blood` needs neither. How do both use the same model code?

## Considered Options

* A library and two programs
* One program that can also serve
* The server as a package that uses the package of `mlx-blood`

## Decision Outcome

Chosen option: "A library and two programs". `src/` holds the model and everything around it, `cli/` the program `mlx-blood`, and `server/` the program `mlx-blood-server`.

The third option was the first plan. Blood refuses it, because a package that another one uses cannot be a program.

### Consequences

* Good, because `mlx-blood` still cannot reach the network. The compiler checks that, and the finished program contains no network function.
* Good, because the package of `mlx-blood` does not depend on `http`.
* Bad, because there are two build commands, and the old one, `blood build mlx.main`, no longer works.
