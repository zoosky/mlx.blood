# The probe's quantized expert inputs against the PyTorch reference of fouroversix, the library whose rule the model names.
# quant.py REF T FOUROVERSIX_SRC, after: mlx-blood inputs REF T
import sys,types,numpy as np,torch
ref,T,src=sys.argv[1],int(sys.argv[2]),sys.argv[3]
for name in ['fouroversix','fouroversix.quantize','fouroversix.quantize.pytorch']:  # without the package files, which load CUDA
    m=types.ModuleType(name); m.__path__=[src+'/'+name.replace('.','/')]; sys.modules[name]=m
from fouroversix.quantize.pytorch.reference import quantize_to_fp4
from fouroversix.utils import ScaleRule
if len(sys.argv)>4:  # any 4th argument: the scale computed in the order of the CUDA kernels, largest * ((1536/row) * (1/6 or 1/4))
    import fouroversix.quantize.pytorch.reference as R
    def kernel_order(b,amax,*,scale_rule,scale_expansion_factor=None):
        enc=torch.tensor(1536.0)/amax; s=(b.abs().amax(-1)*(enc*torch.tensor(0.25 if scale_expansion_factor else 1/6))).clamp(max=448).to(torch.float8_e4m3fn)
        return torch.where(s.float()[:,None]!=0,b*(1/((1/enc)*s.float()[:,None])),0),s
    R.quantize_to_nvfp4=kernel_order
L=lambda v,n: torch.from_numpy(np.fromfile(f'{ref}/{v}.{n}.f32','<f4').copy()).view(T,-1)
res={'nvfp4':[0,0,0.,0,0],'mxfp8':[0,0,0.,0,0]}
for v in range(48):
    layer=v if v<6 else 6+(v-6)%12 if v<42 else v-24; x,got=L(v,'min'),L(v,'quant'); kind='mxfp8' if layer>=20 else 'nvfp4'
    if kind=='nvfp4':
        rows=[]
        for r in x:
            q,s,a=quantize_to_fp4(r[None],scale_rule=ScaleRule.mae,pack_values=False,use_blackwell_scale_layout=False)
            rows.append((q.float().view(-1,16)*s.float()[:,None]).view(-1)*a/1536)
        want=torch.stack(rows); size=16
    else:  # no reference code: the smallest power of two that keeps the block within 448
        b=x.view(-1,32); p=torch.exp2(torch.ceil(torch.log2(b.abs().amax(-1,keepdim=True).clamp(min=1e-30)/448)))
        want=((b/p).clamp(-448,448).to(torch.float8_e4m3fn).float()*p).view(T,-1); size=32
    off=(got-want).abs()>1e-5*want.abs().clamp(min=1e-12); e=res[kind]
    e[0]+=int(off.sum()); e[1]+=off.numel(); e[2]=max(e[2],float((got-want).norm()/want.norm())); e[3]+=int(off.view(-1,size).any(-1).sum()); e[4]+=off.numel()//size
for k,(a,b,c,d,n) in res.items(): print(f'{k}: {a} of {b} values differ, in {d} of {n} blocks, largest relative error of a visit {c:.2e}')
# Which of the two is better where they differ: the sum of absolute errors of a block, which the rule makes small
dif=[]
for v in range(48):
    layer=v if v<6 else 6+(v-6)%12 if v<42 else v-24
    if layer>=20: continue
    x,got=L(v,'min').double(),L(v,'quant').double()
    for i in range(T):
        q,s,a=quantize_to_fp4(x[i].float()[None],scale_rule=ScaleRule.mae,pack_values=False,use_blackwell_scale_layout=False)
        w=((q.float().view(-1,16)*s.float()[:,None])*a/1536).double(); g=got[i].view(-1,16); b=x[i].view(-1,16)
        k=((g-w).abs()>1e-5*w.abs().clamp(min=1e-12)).any(-1)
        if k.any(): eg,ew=(g-b).abs().sum(-1)[k],(w-b).abs().sum(-1)[k]; dif+=((eg-ew)/ew).tolist()
d=np.array(dif); print(len(d),'blocks differ: error of the probe over that of the reference, minus 1: percentiles 0/5/50/95/100',np.percentile(d,[0,5,50,95,100]).round(6),'| equal within 1e-5:',int((abs(d)<1e-5).sum()))
