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
i=torch.tensor([json.load(open(ids))])
with torch.no_grad(): m(input_ids=i,use_cache=False).logits[0].numpy().astype("<f4").tofile(out+"/logits.f32")
T=i.shape[1]
load=lambda v,n: torch.from_numpy(np.fromfile(f'{out}/{v}.{n}.f32','<f4').copy()).view(1,T,-1)
from transformers.models.inkling2_loop import modeling_inkling2_loop as mod
d=torch.arange(T)[:,None]-torch.arange(T)[None]; mask=torch.where(d<0,torch.finfo(torch.float32).min,0.0)[None,None]
layer=lambda v: v if v<6 else 6+(v-6)%12 if v<42 else v-24
for l in m.model.layers: l.self_attn._forward_pre_hooks.clear(); l.self_attn._forward_hooks.clear(); l.mlp._forward_hooks.clear()
with torch.no_grad():
  for L in range(24):
    l=m.model.layers[L]; l.self_attn.float(); l.mlp.float()
    for w in [w for w in range(48) if layer(w)==L]:
        o=l.self_attn(hidden_states=load(w,'q'),key_hidden_states=load(w,'k'),value_hidden_states=load(w,'v'),attention_mask=mask,relative_distance=d,position_ids=torch.arange(T)[None])[0]
        o[0].numpy().astype('<f4').tofile(f'{out}/{w}.wo32.f32'); l.mlp(load(w,'min'))[0].numpy().astype('<f4').tofile(f'{out}/{w}.mout32.f32')
    m.model.layers[L]=torch.nn.Identity()
print('visits in float32',time.time()-t)
