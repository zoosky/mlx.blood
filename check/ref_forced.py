# Inkling 2 Mini of transformers on the CPU, with the arrays of every visit. ref.py MODEL IDS OUT [notrace]
import json,sys,time,os,torch,numpy as np
from transformers import AutoConfig
from transformers.models.inkling2_loop.modeling_inkling2_loop import Inkling2LoopForCausalLM as C
M,ids,out=sys.argv[1:4]; os.makedirs(out,exist_ok=True); t=time.time()
cfg=AutoConfig.from_pretrained(M,local_files_only=True); cfg=getattr(cfg,'text_config',cfg)
if hasattr(cfg,'quantization_config'): del cfg.quantization_config
m,info=C.from_pretrained(M,config=cfg,dtype=torch.bfloat16,local_files_only=True,attn_implementation='eager',output_loading_info=True); m.eval()
print({k:(len(v),list(v)[:8]) for k,v in info.items() if hasattr(v,'__len__')}, m.dtype, 'load',time.time()-t)

def run(tag):
  for n in range(5):
    i=torch.tensor([json.load(open(f'w/f{n}.json'))]); os.makedirs(f'{tag}{n}',exist_ok=True)
    with torch.no_grad(): m(input_ids=i,use_cache=False).logits[0].numpy().astype('<f4').tofile(f'{tag}{n}/logits.f32')
run('fr')
def noisy(mod,a,o):
    g=torch.Generator().manual_seed(1); return (o.float()*(1+(torch.rand(o.shape,generator=g)-0.5)*2**-7)).to(o.dtype)
m.model.embed_tokens.register_forward_hook(noisy); run('fn'); print('done',time.time()-t)
