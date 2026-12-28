# Inkling 2 Mini of transformers on the CPU, with the arrays of every visit. ref.py MODEL IDS OUT [notrace]
import json,sys,time,os,torch,numpy as np
from transformers import AutoConfig
from transformers.models.inkling2_loop.modeling_inkling2_loop import Inkling2LoopForCausalLM as C
M,ids,out=sys.argv[1:4]; os.makedirs(out,exist_ok=True); t=time.time()
cfg=AutoConfig.from_pretrained(M,local_files_only=True); cfg=getattr(cfg,'text_config',cfg)
if hasattr(cfg,'quantization_config'): del cfg.quantization_config
m,info=C.from_pretrained(M,config=cfg,dtype=torch.bfloat16,local_files_only=True,attn_implementation='eager',output_loading_info=True); m.eval()
print({k:(len(v),list(v)[:8]) for k,v in info.items() if hasattr(v,'__len__')}, m.dtype, 'load',time.time()-t)
v=[-1]
def put(n,x): x[0].float().numpy().astype('<f4').tofile(f'{out}/{v[0]}.{n}.f32')
if len(sys.argv)<5:
  for l in m.model.layers:
    def pre(mod,a,kw):
        v[0]+=1; q=kw['hidden_states']; put('q',q); put('k',kw.get('key_hidden_states',q)); put('v',kw.get('value_hidden_states',q))
    l.self_attn.register_forward_pre_hook(pre,with_kwargs=True)
    l.self_attn.register_forward_hook(lambda mod,a,o: put('wo',o[0]))
    l.post_attention_convolution.register_forward_hook(lambda mod,a,o: put('aout',o))
    l.mlp.register_forward_hook(lambda mod,a,o: (put('min',a[0]),put('mout',o)) and None)
def noisy(mod,a,o):
    g=torch.Generator().manual_seed(1); return (o.float()*(1+(torch.rand(o.shape,generator=g)-0.5)*2**-7)).to(o.dtype)
m.model.embed_tokens.register_forward_hook(noisy)
i=torch.tensor([json.load(open(ids))]); t=time.time()
with torch.no_grad(): r=m(input_ids=i,use_cache=False)
print('forward',time.time()-t, r.logits.shape); r.logits[0].numpy().astype('<f4').tofile(out+'/logits.f32')
