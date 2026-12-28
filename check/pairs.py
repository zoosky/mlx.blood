import json,numpy as np
V=200058; L=lambda d:np.fromfile(d+'/logits.f32','<f4').reshape(-1,V).astype('f8')
def lp(z): z=z-z.max(-1,keepdims=True); return z-np.log(np.exp(z).sum(-1,keepdims=True))
for a,b,t in [('sp','fp','probe plain: over the caches vs one step'),('sq','fq','probe quantized: over the caches vs one step'),('fp','fr','probe plain vs reference'),('sp','fr','probe plain over the caches vs reference'),('fq','fr','probe quantized vs reference'),('fn','fr','reference disturbed vs itself')]:
    k=[];s=[]
    for n in range(5):
        p0=len(json.load(open(f'w/p{n}.json')))-1; x,y=L(f'{a}{n}')[p0:],L(f'{b}{n}')[p0:]; p,q=lp(x),lp(y); k+=list((np.exp(q)*(q-p)).sum(-1)); s+=list(x.argmax(-1)==y.argmax(-1))
    print(f'{t:46} KL median {np.median(k):.4f} mean {np.mean(k):.4f} max {max(k):.3f}, same first choice {sum(s)} of {len(s)}')
