# Makes check/reference.bin from the logits of the reference: pack.py WORK OUT. WORK has w/ and the outputs of ref_forced.py and ref.py.
# For every compared position it keeps the 16 most likely tokens with the logarithms of their probabilities. All numbers are 4 bytes,
# little-endian: the count of texts, and for each its tokens, the first one that runs alone, the first position compared, the token IDs,
# and then per position 16 token IDs and 16 f32.
# It also prints the noise floor of src/check.blood: the same measure for the disturbed reference.
import json,sys,numpy as np
S,out=sys.argv[1:3]; V=200058; K=16; CAP=0.1
def lp(z): z=z.astype('f8'); z=z-z.max(-1,keepdims=True); return z-np.log(np.exp(z).sum(-1,keepdims=True))
load=lambda d: np.memmap(f'{S}/{d}/logits.f32','<f4').reshape(-1,V)
ids=lambda n: json.load(open(f'{S}/w/{n}.json'))
texts=[(f'f{n}',f'fr{n}',f'fn{n}',len(ids(f'p{n}')),len(ids(f'p{n}'))-1) for n in range(5)]+[('ids1294','r1294','n1294',1050,0)]
noise={'short':[],'long':[]}
with open(out,'wb') as f:
    np.array([len(texts)],'<u4').tofile(f)
    for name,ref,dist,split,first in texts:
        t=ids(name); r,d=load(ref),load(dist); assert len(r)==len(d)==len(t)
        np.array([len(t),split,first]+t,'<u4').tofile(f)
        for i in range(first,len(t),64):
            q,p=lp(r[i:i+64]),lp(d[i:i+64]); top=np.argsort(-q,-1,kind='stable')[:,:K]; b,a=np.take_along_axis(q,top,-1),np.take_along_axis(p,top,-1)
            for x,y in zip(top,b): x.astype('<u4').tofile(f); y.astype('<f4').tofile(f)
            rb,ra=[np.maximum(1-np.exp(z).sum(-1),1e-6) for z in (b,a)]
            noise['long' if name=='ids1294' else 'short']+=list(np.minimum((np.exp(b)*(b-a)).sum(-1)+rb*np.log(rb/ra),CAP))
for k,v in noise.items(): print(f'noise floor, {k}: {np.mean(v):.5f} over {len(v)} positions')
