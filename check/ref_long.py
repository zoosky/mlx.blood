"""The reference on the GPU, in steps of 512 tokens over its caches, for texts that are too long for the CPU.

Run: ref_long.py MODEL_DIR IDS OUT NOISY FIRST. OUT gets a text in the format of pack.py for the positions from FIRST on, and NOISY the
same tokens with the numbers that a disturbed embedding gives them, as in ref_noise.py.
"""
import json
import sys
import time

import numpy as np
import torch
from transformers import AutoConfig
from transformers.models.inkling2_loop.modeling_inkling2_loop import Inkling2LoopForCausalLM

# Fail instead of pushing other programs out of memory.
torch.mps.set_per_process_memory_fraction(0.75)
model_dir, path, out, noisy, first = *sys.argv[1:5], int(sys.argv[5])
start = time.time()
config = AutoConfig.from_pretrained(model_dir, local_files_only=True)
config = getattr(config, "text_config", config)
if hasattr(config, "quantization_config"):
    del config.quantization_config
model = Inkling2LoopForCausalLM.from_pretrained(model_dir, config=config, dtype=torch.bfloat16, local_files_only=True, attn_implementation="eager")
print("load", round(time.time() - start, 1), flush=True)
model.eval().to("mps")
print("on the GPU", round(time.time() - start, 1), "s,", round(torch.mps.driver_allocated_memory() / 1e9, 1), "GB", flush=True)
ids = json.load(open(path))


def disturb(module, args, output):
    return (output.float() * (1 + (torch.rand(output.shape, generator=gen).to("mps") - 0.5) * 2**-7)).to(output.dtype)


@torch.no_grad()
def run(to, known=None):
    tops, logs, cache = [], [], None
    for at in range(0, len(ids), 512):
        r = model(input_ids=torch.tensor([ids[at:at + 512]], device="mps"), past_key_values=cache, use_cache=True)
        cache = r.past_key_values
        z = r.logits[0, max(first - at, 0):].float()
        if len(z):
            z = z.log_softmax(-1)
            done = sum(map(len, tops))
            top = z.topk(16, -1).indices if known is None else torch.from_numpy(known[done:done + len(z)]).to("mps")
            tops.append(top.cpu().numpy())
            logs.append(z.gather(-1, top).cpu().numpy())
        del r, z
        torch.mps.empty_cache()
        if at % 4096 == 0:
            print(at, round(time.time() - start, 1), "s,", round(torch.mps.driver_allocated_memory() / 1e9, 1), "GB", flush=True)
    with open(to, "wb") as f:
        np.array([1, len(ids), len(ids), first] + ids, "<u4").tofile(f)
        for x, y in zip(np.concatenate(tops), np.concatenate(logs)):
            x.astype("<u4").tofile(f)
            y.astype("<f4").tofile(f)
    return np.concatenate(tops)


best = run(out)
gen = torch.Generator().manual_seed(1)
model.model.embed_tokens.register_forward_hook(disturb)
run(noisy, best)
print("done", round(time.time() - start, 1))
