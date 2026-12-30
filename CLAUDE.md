# mlx.blood

Inkling 2 Mini on Apple Silicon: the model in Blood, the arithmetic in MLX through `src/mlx_shim.c`.

The context is in `specs/content/`. Read before changing code:

- `model.md`: what the code computes, and the pitfalls
- `epics/e001-inkling-2-mini-on-mlx.md`: the goal and the order of the work
- the feature page of the task, and `decisions/`

Use the words of `specs/content/glossary/terms/`. After work on a feature, record commands, numbers, and what is not verified in its page, and tick only acceptance items that have evidence.

## Commands

```sh
export PATH="$HOME/.blood/bin:$PATH"
blood check
blood build mlx_cli.main --release -o mlx-blood
blood build mlx_server.main --release -o mlx-blood-server
./mlx-blood chat $M "Question"      # answer on stdout, thinking and times on stderr
./mlx-blood bridge                  # needs no model
blood test                          # needs the GPU, no model
./mlx-blood check $M                # the whole model against stored results, 40 seconds; M is the snapshot directory
work/ref/bin/python check/server.py $M   # the server from outside, see check/README.md
cd specs && accent validate         # after changes to the specs
cd specs && accent serve            # https://127.0.0.1:4431
cd specs && accent new --path content/features feature "Title"   # also bug, epic, decision, glossary; see accent new --help
```

Run `blood test` and `check` after every change to the code. Each finds mistakes that the other does not, see `features/f003-fast-checks.md`.

`blood guide language|packages|ffi|testing` explains Blood. `check/README.md` has the comparisons with the reference, which needs about 50 GB of free memory: do not run it next to `mlx-blood`.
