import sys,numpy as np
V=200058; a,b=[np.memmap(f'{d}/logits.f32','<f4').reshape(-1,V) for d in sys.argv[1:3]]; n=min(len(a),len(b))
def lp(z): z=z.astype('f8'); z=z-z.max(-1,keepdims=True); return z-np.log(np.exp(z).sum(-1,keepdims=True))
kl=np.concatenate([(np.exp(q)*(q-p)).sum(-1) for p,q in ((lp(a[i:i+64]),lp(b[i:i+64])) for i in range(0,n,64))])
same=np.concatenate([a[i:i+64].argmax(-1)==b[i:i+64].argmax(-1) for i in range(0,n,64)])
step=int(sys.argv[3]) if len(sys.argv)>3 else 64
for i in range(0,n,step): print(i,f'KL median {np.median(kl[i:i+step]):.4f} mean {kl[i:i+step].mean():.4f} max {kl[i:i+step].max():.3f} same {int(same[i:i+step].sum())}/{len(same[i:i+step])}')
print('worst',[(int(i),round(float(kl[i]),2)) for i in np.argsort(-kl)[:12]], 'overall median',np.median(kl))
