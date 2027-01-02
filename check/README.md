# Checks

For every day there is `./mlx-blood check $M`, which needs only `reference.bin` and `texts.json` from here. `./mlx-blood check $M check $D` also checks the drafter in the folder `D`. The scripts below made those files, and they help to find the place of a mistake.

These scripts compare `mlx-blood` with the `transformers` implementation, with Ollama, and with the quantizer of `fouroversix`. The results are in `specs/content/features/f001-forward-pass.md`.

They need about 50 GB of free memory, so do not run `mlx-blood` at the same time as a `ref*.py` script. All of them run in a work directory with the scripts and the token files in `w/`:

```sh
mkdir -p work && cd work && mkdir -p w && cp ../check/*.py ../check/ids/*.json w/
uv venv --python 3.13 ref && uv pip install --python ref/bin/python transformers==5.27.1 torch==2.16.0 numpy safetensors accelerate jinja2
PY=ref/bin/python; P=../mlx-blood; M=/path/to/the/model/snapshot; export HF_HUB_OFFLINE=1
```

| Token file | Content |
| --- | --- |
| `ids19` | The first prompt with its chat format |
| `ids1294`, `ids300` | The README of `llama.blood` as a user message, and the first 300 tokens of that |
| `pN`, `oN`, `fN` | The 5 prompts, Ollama's tokens with their lead, and both in one list |

```sh
# Gates 1 and 2
$P bridge; $P decode $M

# Gate 3: every visit alone, and the quantized inputs of the experts
$PY w/ref32.py $M w/ids300.json r300
$P visits $M r300 300 plain;         $PY w/visits.py r300
$P visits $M r300 300 plain precise; $PY w/visits.py r300
$P inputs r300 300; $PY w/quant.py r300 300 FOUROVERSIX_SOURCE/src; $PY w/quant.py r300 300 FOUROVERSIX_SOURCE/src kernel

# The whole model, against the reference and against the noise of the reference. The same with ids1294, where ref.py makes r1294.
mkdir -p p300; $P trace $M w/ids300.json p300 plain; $PY w/bins.py p300 r300
$PY w/ref_noise.py $M w/ids300.json n300 notrace;    $PY w/bins.py n300 r300
$PY w/ref.py $M w/ids1294.json r1294 notrace
mkdir -p s1294; $P trace $M w/ids1294.json s1294 plain 1250; $PY w/bins.py s1294 r1294

# Gate 4. prompts.py asks Ollama again and overwrites pN and oN. forced_ids.py then makes fN.
$PY w/prompts.py $M . LLAMA_BLOOD; $PY w/forced_ids.py $M
for n in 0 1 2 3 4; do $P generate $M w/p$n.json 32 > w/g$n.txt; $P generate $M w/p$n.json 32 plain > w/h$n.txt; done; $PY w/tokens.py $M .
$PY w/ref_forced.py $M x x
for n in 0 1 2 3 4; do
    L=$($PY -c "import json; print(len(json.load(open('w/p$n.json'))))"); mkdir -p fp$n fq$n sp$n sq$n
    $P trace $M w/f$n.json fp$n plain;    $P trace $M w/f$n.json fq$n quant
    $P trace $M w/f$n.json sp$n plain $L; $P trace $M w/f$n.json sq$n quant $L
done
$PY w/forced.py; $PY w/pairs.py
```

## The stored reference

`pack.py` makes `reference.bin` from the outputs of `ref_forced.py` (`fr*`, `fn*`), `ref.py` (`r1294`), and the disturbed run of `ref_noise.py` (`n1294`) in the work directory:

```sh
$PY w/ref_noise.py $M w/ids1294.json n1294 notrace
$PY ../check/pack.py . ../check/reference.bin
```

## Long texts

`ref_long.py` runs the reference on the GPU, in steps of 512 tokens, which takes minutes instead of hours. It needs 57 GB for 20,480 tokens and stops by itself above 62 GB. On `ids1294` it differs from the reference on the CPU by 0.0269, as much as the noise floor there.

`long.bin` has its results for the positions 16,384 to 20,479 of the documents of llama.blood. After changes to attention, compare with it, which takes 45 seconds:

```sh
./mlx-blood compare $M check/long.bin plain
```

The mean of its 4 lines was 0.0167. The noise floor is 0.0170. Without the growth of the queries past position 8,192 it was 0.0222.

To make it again, with IDS a JSON list of tokens:

```sh
$PY ../check/ref_long.py $M IDS long.bin noisy.bin 16384; $PY ../check/floor.py long.bin noisy.bin
```

## The stored tokens

`texts.py` makes `texts.json` with the tokenizer and the chat template of the model in `transformers`. `unicode.py` makes the table of characters for the tokenizer. Both run in the directory of the repository and need little memory:

```sh
work/ref/bin/python check/texts.py $M check/texts.json
work/ref/bin/python check/unicode.py src/unicode.blood
work/ref/bin/python check/fuzz_tokens.py $M 0 work    # random texts, 10 seconds. Other seeds make other texts
```

## The terminal

`terminal.py` holds conversations on a pseudo terminal, with Ctrl-C at the prompt, in the thinking, in the answer, and while a long text is read, with long and pasted questions, and with Ctrl-Z. It says WRONG where it can judge. Read the rest: the answers must be Pontifex, the number where the counting stopped, 7, Marwick, and 5. It runs with `--temp 0`, so that the answers do not change from run to run.

```sh
python3 check/terminal.py ./mlx-blood $M      # with 1, 2, 3, or 4 at the end, only that part
```

## The server

`server.py` starts `mlx-blood-server` on a free port and uses it with the `openai` package and with plain connections: answers, a conversation, two that take turns, tools, a small agent, a long text, wrong requests, several requests at once, answers in turn, instructions that two conversations share, conversations that go on after a restart and after a crash, closed connections, and the speed next to `chat`.

```sh
uv pip install --python work/ref/bin/python openai==3.77.0
work/ref/bin/python check/server.py $M        # or only some parts: answers talk turns share begin tools agent long errors line restart crash speed
work/ref/bin/python check/server.py $M --draft $D    # with the drafter in the folder D
```

Run it alone, and the model check and `blood test` too. The server needs up to 28 GB, and two of them next to another model can need more memory than the GPU gets.

## GPU time

`gpu_time.m` records the GPU times of every Metal command buffer and the functions in it. It needs no Xcode. The first run shows how long the GPU is busy per token. The second one puts every function into a buffer of its own, which is slower but gives a time for each. Dependent functions do not overlap there, so their sum is a little larger.

```sh
clang -dynamiclib -O2 -fobjc-arc -o gpu_time.dylib ../check/gpu_time.m -framework Metal -framework Foundation -framework QuartzCore
GPU_OUT=a.tsv DYLD_INSERT_LIBRARIES=$PWD/gpu_time.dylib $P generate $M w/p0.json 40; python3 ../check/gpu_time.py a.tsv
GPU_OUT=b.tsv MLX_MAX_OPS_PER_BUFFER=0 DYLD_INSERT_LIBRARIES=$PWD/gpu_time.dylib $P generate $M w/p0.json 24; python3 ../check/gpu_time.py b.tsv x
```

## The coding agent

`agent.py` lets OpenCode do 10 small tasks with the server, and judges them with checks that the agent does not see. OpenCode runs commands without asking, so the script puts it in a sandbox of macOS, and stops if the sandbox does not hold. It needs `opencode` and `node`, and the ports 8090 to 8092. See F012 for the results.

```sh
python3 check/agent.py work/agent selftest       # the checks and the sandbox, without the model
python3 check/agent.py work/agent $M             # about 9 minutes, or name some tasks
python3 check/agent.py work/agent $M --draft $D  # with the drafter in the folder D
python3 check/agent.py work/agent $M --restart keep pages  # up to 4 restarts of the server in each task
```

`--restart keep` shows how long the first token takes after each restart, with saved conversations, and `--restart forget` the same without them. All tasks take about 10 minutes with it. `--draft` comes before `--restart`. See F014 for the results.
